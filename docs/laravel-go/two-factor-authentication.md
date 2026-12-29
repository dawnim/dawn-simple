# 双因素认证

- [简介](#introduction)
- [设置](#setting-up)
- [登录时进行二次验证](#challenging-users-at-login)
- [管理双因素认证](#managing-two-factor-authentication)
    - [显示二维码](#displaying-the-qr-code)
    - [确认设置](#confirming-setup)
    - [重新生成恢复码](#regenerating-recovery-codes)
    - [停用双因素认证](#disabling-two-factor-authentication)
- [测试](#testing)

<a name="introduction"></a>
## 简介

双因素认证为用户账户增加了一层保护。即使密码泄露，登录者仍需输入用户手机上的身份验证器生成的六位验证码。无法使用身份验证器时，用户可以改用一条恢复码登录。

Laravel 负责生成用于绑定身份验证器的二维码，并校验基于时间的一次性验证码和恢复码。应用需要提供两个页面，一个供用户管理身份验证器，另一个供用户输入验证码以完成登录。

<a name="setting-up"></a>
## 设置

配置好[会话认证](authentication.md)后，请编写[迁移](migrations.md)，为 `users` 表添加一个允许为空的文本列：

```go
db.From(ctx).Schema().Alter(ctx, "users", func(table *db.Blueprint) {
	table.Text("two_factor").Nullable()
})
```

接下来，将相应的字段添加到`models/user.go`中的`User`模型中，并使用值接收器实现`auth.TwoFactorAuthenticatable`。此[加密列](encryption.md)存储用户的验证器密钥和未使用的恢复码，并保持`nil`直到用户确认设置：

```go
package models

import (
	"go.laravel.com/auth"
	"go.laravel.com/crypt"
)

type User struct {
	ID            int64                                       `json:"id"`
	Name          string                                      `json:"name"`
	Email         string                                      `json:"email"`
	Password      string                                      `json:"-"`
	RememberToken *string                                     `json:"-"`
	TwoFactor     *crypt.Encrypted[auth.TwoFactorCredentials] `json:"-"`
	// ...
}

func (u User) TwoFactorAccount() string {
	return u.Email
}

func (u User) TwoFactorCredentials() *auth.TwoFactorCredentials {
	if u.TwoFactor == nil {
		return nil
	}

	return &u.TwoFactor.Value
}
```

`TwoFactorAccount`返回用户扫描二维码时身份验证器应用中显示的账户标签（通常是他们的邮箱地址）。要检查用户是否启用了双因素认证，请调用`auth.HasTwoFactor(user)`，返回`false`，直到用户确认设置。

<a name="challenging-users-at-login"></a>
## 登录时进行二次验证

现有的[登录处理函数](authentication.md#attempting-a-login)无需修改。如果用户启用了双因素认证，`auth.Attempt` 会发起二次验证并返回 `auth.ErrTwoFactorRequired`。在用户输入有效验证码前，用户仍是访客。返回 `web.Fail(err)` 会把浏览器请求重定向到 `two-factor.challenge` 路由，对 JSON 请求则返回 `{"two_factor": true}`。如果处理函数会根据非空错误记录登录失败或统计失败次数，请先检查 `errors.Is(err, auth.ErrTwoFactorRequired)`，避免将等待二次验证误判为登录失败。

直接调用 `auth.Login` 会让用户立即登录。若需手动登录用户（例如在[密码重置处理函数](passwords.md#logging-the-user-in-after-a-reset)中），请使用 `auth.LoginWithTwoFactor(r, user, false)`，确保启用了双因素认证的用户仍需输入验证码。

在`routes/web.go`中将二次验证路由与你的登录路由一起添加，将 GET 路由命名为`two-factor.challenge`，以便 Laravel 在用户提交密码后将用户重定向到那里：

```go
route.Middleware(auth.RedirectIfAuthenticated{}).Group(func(route *routing.Router) {
	route.Get("/two-factor-challenge", twofactor.ShowChallenge).Name("two-factor.challenge")
	route.Post("/two-factor-challenge", twofactor.Challenge)
})
```

在 `http/handlers/twofactor/twofactor.go` 中，显示二次验证表单之前先检查 `auth.ChallengedUser[models.User](r)`，再将用户提交的验证码传给 `auth.CompleteTwoFactorChallenge`：

```go
package twofactor

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

func ShowChallenge(r *web.Request) *web.Response {
	user, err := auth.ChallengedUser[models.User](r)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil {
		return web.RedirectRoute("login")
	}

	return inertia.Render("Auth/TwoFactorChallenge", inertia.Props{})
}

type ChallengeForm struct {
	Code string `json:"code"`
}

func (f *ChallengeForm) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Code, rule.Required))
}

func Challenge(r *web.Request) *web.Response {
	form, err := r.Validate[ChallengeForm]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.CompleteTwoFactorChallenge(r, form.Code); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntendedRoute("dashboard")
}
```

二次验证表单应使用文本框，以便用户输入以零开头的验证码或粘贴恢复码。每个码只能使用一次。验证失败时，Laravel 不会将 `code` 暂存为上次输入。验证成功后，Laravel 会让用户登录，并沿用登录表单的“记住我”选项。

请在 `code` 字段旁显示验证错误。Laravel 将每个账户的尝试次数限制为每分钟五次，即使重新发起登录也不会重置限制。待完成的二次验证会在十分钟后过期，此时 `auth.ChallengedUser` 返回 `nil`。登录页应显示会话中的 `status` 消息，说明为何需要重新登录。

当登录请求需要 JSON 时，Laravel 响应`{"two_factor": true}`而不是重定向。然后，客户端应使用同一会话将代码提交到你的二次验证路由。无效代码返回`422`响应，过多尝试返回`429`，而你的二次验证处理函数选择成功响应（例如，返回 JSON 而不是上面显示的重定向）。

<a name="managing-two-factor-authentication"></a>
## 管理双因素认证

要让用户启​​用、确认或禁用二步验证并查看其恢复码，请在`routes/web.go`中注册你的安全设置路由。由于这些路由管理敏感的账户设置，因此你可以使用`auth.RequirePassword`中间件通过[密码确认](authentication.md#password-confirmation)来保护它们：

```go
route.Middleware(auth.RequirePassword{}).Group(func(route *routing.Router) {
	route.Get("/settings/two-factor", twofactor.Show)
	route.Post("/settings/two-factor", twofactor.Enable)
	route.Post("/settings/two-factor/confirm", twofactor.Confirm)
	route.Post("/settings/two-factor/recovery-codes", twofactor.RegenerateRecoveryCodes)
	route.Delete("/settings/two-factor", twofactor.Disable)
})
```

下面的部分将逐步介绍每个处理函数的实现。

<a name="displaying-the-qr-code"></a>
### 显示二维码

用户选择启用双因素认证时，调用 `auth.EnableTwoFactor` 开始设置。Laravel 会将未完成的设置保存在会话中，因此刷新页面仍会显示同一个二维码。在 `http/handlers/twofactor/twofactor.go` 中，将二维码和手动设置所需的密钥传给页面：

```go
func Enable(r *web.Request) *web.Response {
	if err := auth.EnableTwoFactor(r); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}

func Show(r *web.Request) *web.Response {
	user := models.CurrentUser(r)

	pending, err := auth.PendingTwoFactorSetup(r)
	if err != nil {
		return web.Fail(err)
	}

	var setup any
	if pending != nil {
		svg, err := pending.QRCodeSVG()
		if err != nil {
			return web.Fail(err)
		}

		setup = map[string]string{
			"qrCode": svg,
			"key":    pending.Secret(),
		}
	}

	var recoveryCodes any
	if credentials := user.TwoFactorCredentials(); credentials != nil {
		recoveryCodes = credentials.RecoveryCodes()
	}

	return inertia.Render("Settings/TwoFactor", inertia.Props{
		"setup":         setup,
		"recoveryCodes": recoveryCodes,
	})
}
```

当存在`setup`时，显示 SVG 并要求用户使用其身份验证器应用扫描它，或者如果无法扫描它，则手动输入设置密钥。`recoveryCodes`的`null`值表示用户尚未启用双因素认证，而空列表表示他们已使用所有恢复码。

使用 Inertia，启用[历史加密](inertia.md#history-encryption)并清除注销历史记录，以使这些值远离浏览器的后退按钮。

<a name="confirming-setup"></a>
### 确认设置

在登录时要求输入代码之前，请确保用户可以生成代码。要求他们输入应用中的第一个代码并将其传递给`auth.ConfirmTwoFactor`：

```go
type ConfirmTwoFactor struct {
	Code string `json:"code"`
}

func (ConfirmTwoFactor) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

func (f *ConfirmTwoFactor) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Code, rule.Required))
}

func Confirm(r *web.Request) *web.Response {
	form, err := r.Validate[ConfirmTwoFactor]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.ConfirmTwoFactor(r, form.Code); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

验证码匹配后，Laravel 会启用双因素认证并生成八个恢复码。`Confirm` 会将用户重定向回设置页，此时可在 `user.TwoFactorCredentials()` 上通过 `RecoveryCodes()` 获取恢复码：

```go
if credentials := user.TwoFactorCredentials(); credentials != nil {
	codes := credentials.RecoveryCodes()
	// ...
}
```

通常只在用户刚刚确认设置后，或明确选择查看或重新生成恢复码时，才在界面中显示恢复码。请提醒用户将恢复码存放在无需手机也能访问的安全位置。

<a name="regenerating-recovery-codes"></a>
### 重新生成恢复码

如果用户丢失密码或使用了最后一个密码，请拨打`auth.RegenerateRecoveryCodes`。新代码立即替换所有以前的代码：

```go
func RegenerateRecoveryCodes(r *web.Request) *web.Response {
	if err := auth.RegenerateRecoveryCodes(r); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

<a name="disabling-two-factor-authentication"></a>
### 停用双因素认证

要取消尚未完成的设置或停用双因素认证，请调用 `auth.DisableTwoFactor`。如果用户已确认启用，Laravel 会删除验证器密钥和剩余的恢复码，并注销该用户在其他浏览器中的会话：

```go
func Disable(r *web.Request) *web.Response {
	if err := auth.DisableTwoFactor(r); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

要配对新手机，用户必须首先禁用双因素认证。已开机状态下拨打`auth.EnableTwoFactor`不会生成新的二维码。当用户[再次启用它](#displaying-the-qr-code)时，要求他们用新手机扫描二维码，然后[确认设置](#confirming-setup)。在他们这样做之前，仅凭密码就足以登录。

<a name="testing"></a>
## 测试

要在不扫描二维码的情况下测试设置，请在开始设置的响应上调用`TwoFactorCode`。它返回用户的身份验证器应用现在显示的六位代码。因为测试客户端跨请求携带 cookie，所以 Laravel 在同一个会话中找到挂起的设置：

```go
package feature_test

import (
	"net/url"
	"testing"

	"go.laravel.com/auth"

	"app/database/factories"
	"app/tests"
)

func TestUsersCanEnableTwoFactor(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	setup := client.ActingAs(&user).
		PasswordConfirmed().
		Post("/settings/two-factor", nil)

	client.ActingAs(&user).
		From("/settings/two-factor").
		Post("/settings/two-factor/confirm", url.Values{
			"code": {setup.TwoFactorCode()},
		}).
		AssertRedirectBack().
		AssertValid()

	client.Refresh(&user)

	if !auth.HasTwoFactor(&user) {
		t.Fatal("expected two-factor authentication to be enabled")
	}
}
```

如果你正在测试登录，则可以完全跳过设置。创建`auth.GenerateTwoFactorCredentials(client.Context())`用户并提交`CurrentCode(client.Context())`返回的代码：

```go
package feature_test

import (
	"net/url"
	"testing"

	"go.laravel.com/auth"
	"go.laravel.com/crypt"

	"app/database/factories"
	"app/models"
	"app/tests"
)

func TestALoginRequiresBothFactors(t *testing.T) {
	client := tests.New(t)

	credentials, err := auth.GenerateTwoFactorCredentials(client.Context())
	if err != nil {
		t.Fatal(err)
	}

	user := client.Create(factories.User, func(u *models.User) {
		u.TwoFactor = new(crypt.NewEncrypted(credentials))
	})

	client.Post("/login", url.Values{
		"email":    {user.Email},
		"password": {"password"},
	}).
		AssertRedirect("/two-factor-challenge").
		AssertGuest()

	client.Post("/two-factor-challenge", url.Values{
		"code": {credentials.CurrentCode(client.Context())},
	}).
		AssertAuthenticatedAs(&user)
}
```
