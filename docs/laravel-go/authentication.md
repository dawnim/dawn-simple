# 身份认证

- [简介](#introduction)
- [设置](#setting-up)
    - [您的用户类型](#your-user-type)
    - [会话中间件](#the-session-middleware)
    - [自定义用户查找逻辑](#finding-users-yourself)
    - [命名页面](#naming-pages)
- [用户登录](#logging-users-in)
    - [尝试登录](#attempting-a-login)
    - [限制登录尝试](#throttling-login-attempts)
    - [记住用户](#remembering-users)
    - [使用已有用户对象登录](#logging-in-a-user-you-already-have)
    - [自行处理登录失败](#handling-a-failed-login-yourself)
- [检索登录用户](#retrieving-the-logged-in-user)
- [保护路由](#protecting-routes)
    - [重定向未登录用户](#redirecting-guests)
    - [仅供访客使用的页面](#pages-for-guests-only)
- [注销](#logging-out)
    - [退出当前设备](#logging-out-the-current-device)
    - [注销其他设备](#logging-out-other-devices)
- [密码确认](#password-confirmation)
- [更改密码](#changing-a-password)
- [无状态认证](#stateless-authentication)
    - [备用认证守卫](#fallback-guards)
    - [可选认证](#optional-authentication)
- [事件](#events)
    - [派发 `Registered` 事件](#dispatching-the-registered-event)
    - [事件数据与监听器行为](#event-payloads-and-listener-behavior)
- [测试](#testing)

<a name="introduction"></a>
## 简介

Laravel 的会话认证支持校验密码、通过[会话](session.md)和“记住我”Cookie 保持登录状态、[重置忘记的密码](passwords.md)以及[验证电子邮件地址](verification.md)。页面和表单由应用自行提供。要支持 Google、GitHub 或 Microsoft 登录，请参阅[社交登录指南](social-login.md)。

身份认证通过“认证守卫”和“用户提供者”进行。守卫识别每个传入请求的用户，而提供者从存储（通常是你的`users`表）加载该用户。`auth.Session`中间件在`web`路由上使用 cookie。在`api`路由上，你可以[颁发个人访问令牌或共享你的前端会话](api-authentication.md)条。

一旦身份验证确定了用户是谁，[授权](authorization.md)就决定他们可以执行哪些操作。

<a name="setting-up"></a>
## 设置

新应用包括`User`模型、`users`表的迁移以及`bootstrap/app.go`中的会话中间件，同时将登录、注册和注销路由留给你的应用。下面的部分将介绍每个部分，以便你可以自定义它们（例如，通过用户名而不是邮件登录用户）。

<a name="your-user-type"></a>
### 您的用户类型

你的用户是实现`auth.Authenticatable`的[模型](models.md)。它的方法返回用户的 ID、密码的[哈希](hashing.md)和记住令牌。新应用中的`User`模型，在`models/user.go`中，看起来像这样：

```go
package models

import (
	"strconv"
	"time"
)

type User struct {
	ID              int64      `json:"id"`
	Name            string     `json:"name"`
	Email           string     `json:"email"`
	EmailVerifiedAt *time.Time `json:"email_verified_at"`
	Password        string     `json:"-"`
	RememberToken   *string    `json:"-"`
	CreatedAt       time.Time  `json:"created_at"`
	UpdatedAt       time.Time  `json:"updated_at"`
}

func (u User) AuthIdentifier() string {
	return strconv.FormatInt(u.ID, 10)
}

func (u User) AuthPassword() string {
	return u.Password
}

func (u User) AuthRememberToken() string {
	if u.RememberToken == nil {
		return ""
	}

	return *u.RememberToken
}
```

`json:"-"`标签将密码哈希和记住令牌保留在保存用户的每个页面和 JSON 响应之外，因此当您添加自己的字段时请保留它们。

`users`表需要一个`password`列和一个可为空的`remember_token`列。新应用程序中的[迁移](migrations.md)同时创建：

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

func createUsersTable(ctx context.Context) error {
	return schema.Create(ctx, "users", func(table *schema.Blueprint) {
		table.ID()
		table.String("name")
		table.String("email").Unique()
		table.Timestamp("email_verified_at").Nullable()
		table.String("password")
		table.RememberToken()
		table.Timestamps()
	})
}
```

<a name="the-session-middleware"></a>
### 会话中间件

`auth.Session`中间件将登录用户的 ID 保留在会话中，并在每次请求时加载用户。它需要会话，因此将其附加到`web`组，在`StartSession`之后。新应用程序在`bootstrap/app.go`中执行此操作：

```go
import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"

	"app/models"
)

Middleware: func(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(auth.Session[models.User]{})
},
```

type 参数命名您的用户类型。如果没有其他设置，`auth.Session`会在该模型的表中查找用户，并且用户使用其电子邮件地址登录。要通过其他列（例如用户名）登录，请设置`Username`：

```go
m.Web.Append(auth.Session[models.User]{Username: "username"})
```

如果你需要将特定账户（如已暂停的用户）排除在你的申请之外，你可以[自己寻找用户](#finding-users-yourself)或在[登录](#handling-a-failed-login-yourself)期间检查其账户状态。

一个应用程序对于一种用户类型有一个`auth.Session`个中间件。对于管理员等角色，请将角色存储在`User`模型中，并在[能力](authorization.md)中检查。

<a name="finding-users-yourself"></a>
### 自定义用户查找逻辑

Laravel 查找登录的用户，在每个请求上加载登录的用户，并用`auth.ModelUsers`存储新密码，这会读取和写入你的用户模型的表。如果你需要自定义这些查询，请编写一个嵌入`auth.ModelUsers`的类型并替换你需要的方法。例如，如果你的`users`表有一个可以为空的`suspended_at`列，那么`models/users.go`中的这种类型会排除已暂停的账户：

```go
package models

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/model"
)

type Users struct {
	auth.ModelUsers[User]
}

func (Users) Find(ctx context.Context, id string) (*User, error) {
	user, err := model.Query[User]().WhereNull("suspended_at").Find(ctx, id)

	return &user, err
}

func (Users) FindForLogin(ctx context.Context, email string) (*User, error) {
	user, err := model.Query[User]().WhereNull("suspended_at").WhereEq("email", email).First(ctx)

	return &user, err
}

func (u Users) FindByEmail(ctx context.Context, email string) (*User, error) {
	return u.FindForLogin(ctx, email)
}
```

然后将类型注册到`bootstrap/app.go`中，并以你的用户类型作为类型参数：

```go
Users: []laravel.UserProvider{laravel.Users[models.User](models.Users{})},
```

然后，Laravel 在找到用户的任何地方都使用您的类型：通过`auth.Session`登录，通过[请求认证守卫](#stateless-authentication)、[密码重置](passwords.md)和[邮箱验证](verification.md)验证路由。已登录的暂停用户将在下一个请求时注销。

当查询没有匹配到任何行时，原样返回其错误，Laravel 将用户视为失踪。要拒绝你的查询找到的用户，请返回`auth.ErrUserNotFound`。例如，这个版本的`Find`检查模型上的`Suspended`方法而不是列：

```go
func (Users) Find(ctx context.Context, id string) (*User, error) {
	user, err := model.Find[User](ctx, id)
	if err != nil {
		return nil, err
	}
	if user.Suspended() {
		return nil, auth.ErrUserNotFound
	}

	return &user, nil
}
```

<a name="naming-pages"></a>
### 命名页面

Laravel 需要知道哪些路由服务于一些核心身份验证页面，因此它可以将访客重定向到您的登录表单并构建密码重置和电子邮件验证链接。 Laravel 通过其[路由名称](routing.md#named-routes)找到每个页面，因此为您的应用程序提供具有以下名称的路由：

| 路由名称 | 页面 | 谁将用户发送到那里 |
| --- | --- | --- |
| `login` | 登录页面 | [`Authenticate`](#redirecting-guests)，给客人 |
| `dashboard`，否则`home` | 登录用户的家 | [`RedirectIfAuthenticated`](#pages-for-guests-only)，针对已登录用户 |
| `password.confirm` | 确认用户当前密码的表单 | [`RequirePassword`](#password-confirmation) |
| `password.reset` | 设置新密码的表单 | 链接在[密码重置电子邮件](passwords.md#sending-reset-links) |
| `two-factor.challenge` | 要求输入双因素代码的表格 | [`Attempt`](#attempting-a-login)和[`LoginWithTwoFactor`](two-factor-authentication.md#challenging-users-at-login) |
| `verification.notice` | 要求用户验证电子邮件的页面 | [`RequireVerifiedEmail`](verification.md#requiring-a-verified-email) |
| `verification.verify` | 验证电子邮件的处理函数 | 链接在[验证邮件](verification.md#sending-verification-links) |

例如，`routes/web.go`中的这条路由命名您的登录页面：

```go
route.Get("/login", sessions.Create).Name("login")
```

您不需要命名每个页面，只需命名您的应用程序所具有的页面即可。例如，如果您的用户未验证其电子邮件，请省略`verification.notice`和`verification.verify`。 Laravel 邮件中的链接填写了其路由的一些参数，因此`password.reset`路由需要`{token}`参数，`verification.verify`路由需要`{id}`和`{hash}`参数。

<a name="logging-users-in"></a>
## 用户登录

用户通过登录页面上的表单登录。表单发布到的处理函数检查用户的电子邮件和密码，然后将用户存储在会话中，以便您的处理函数可以在以后的请求中检索它们。

<a name="attempting-a-login"></a>
### 尝试登录

在该处理函数中，验证表单并将电子邮件和密码传递给`auth.Attempt`。它找到用户，检查密码，然后登录：

```go
package sessions

import (
	"go.laravel.com/auth"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type Login struct {
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
	Remember bool   `json:"remember"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Attempt(r, form.Email, form.Password, form.Remember); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntendedRoute("dashboard")
}
```

当电子邮件或密码错误时，`Attempt`返回[数据验证](validation.md)错误。浏览器返回到带有“这些凭据与我们的记录不匹配”的表单。在`email`字段上，JSON客户端得到`422`。如果将`auth.Session`设置为`Username`，则错误会出现在该字段上，因此请为表单字段指定相同的名称。

如果您的登录页面还有注册表单，请使用`r.ValidateIn[Login]("login")`而不是`r.Validate`来验证登录表单。然后，凭据错误会与表单的其他错误一起进入`login`错误包，因此视图会使用`{{error "email" "login"}}`读取它。要了解更多信息，请查看验证指南的[具有多种表单的页面](validation.md#pages-with-several-forms)部分。

成功后，`Attempt`为会话提供一个新的 ID 并将用户存储在其中。 `auth.RedirectIntendedRoute`将用户发送到他们在[`Authenticate`](#redirecting-guests)发送登录之前尝试访问的页面，或者发送到您为其指定的命名路由（`auth.RedirectIntended`返回到路径字符串）。

Laravel 使用 bcrypt 对密码进行哈希处理。当您提出`BCRYPT_ROUNDS`时，`Attempt`在用户下次登录时再次对用户的密码进行新一轮的哈希处理，如[哈希](hashing.md#determining-if-a-password-needs-to-be-rehashed)所述。

<a name="throttling-login-attempts"></a>
### 限制登录尝试

为了减慢密码猜测速度，`auth.Attempt`和`auth.Validate`允许同一[客户端网络](middleware.md#trusting-proxies)每次登录每分钟尝试五次。Laravel 按 IPv4 地址或 IPv6 `/64`网络进行尝试计数。如需更改登录表单的限制，请调用`auth.AttemptThrottled`：

```go
package sessions

import (
	"go.laravel.com/auth"
	"go.laravel.com/rate"
	"go.laravel.com/web"
)

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	err = auth.AttemptThrottled(
		r,
		form.Email,
		form.Password,
		form.Remember,
		rate.PerMinute(3),
	)
	if err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntendedRoute("dashboard")
}
```

Laravel 在检查密码之前对每次尝试进行计数，并在密码匹配时清除计数。一旦用户达到限制，Laravel 会将他们发送回表单，并在登录字段上显示一条消息，告诉他们需要等待多少秒。JSON 客户端收到状态为`429`的相同消息。在此示例中，用户每 20 秒获得一次尝试返回。

该限制忽略邮箱地址或用户名中的大小写、重音符号以及周围的空格。如果你运行多个服务器，请使用[共享缓存](rate-limiting.md#cache-configuration)，以便它们都强制执行相同的限制。

如果用户启用了[双因素认证](two-factor-authentication.md)，Laravel 会将他们重定向到你的二次验证页面，然后使用相同的登录处理函数进行登录。双因素代码有其自己的速率限制，因此开始新登录不会给攻击者带来额外的猜测。

<a name="remembering-users"></a>
### 记住用户

许多应用程序在其登录表单上显示“记住我”复选框。将复选框的值传递给`Attempt`作为其最后一个参数：

```go
if err := auth.Attempt(r, form.Email, form.Password, form.Remember); err != nil {
	return web.Fail(err)
}
```

记住的用户会获得一个加密的 cookie`remember_web`，有效期为 400 天。他们的会话过期后，cookie 会在他们下次访问时再次将他们登录。

要检查记住 cookie 是否在此请求中登录了用户，请调用`auth.ViaRemember`。一旦浏览器使用新的会话，即使浏览器仍然发送 cookie，`auth.ViaRemember`也会返回`false`：

```go
if auth.ViaRemember(r) {
	// The remember cookie signed the user in...
}
```

如果你的应用需要记住的登录名尽快过期，请在`bootstrap/app.go`中的`auth.Session`上设置`RememberFor`：

```go
Middleware: func(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(auth.Session[models.User]{RememberFor: 30 * 24 * time.Hour})
},
```

<a name="logging-in-a-user-you-already-have"></a>
### 使用已有用户对象登录

如果你刚刚注册了用户，你可能希望立即让他们登录。将用户传递至`auth.Login`即可登录，无需输入密码或双因素代码。最后一个参数表示是否记住它们。例如，注册处理函数可以在创建账户后调度[`Registered` 活动](#events)，然后登录新用户：

```go
package registrations

import (
	"go.laravel.com/auth"
	"go.laravel.com/event"
	"go.laravel.com/hash"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type SignUp struct {
	Name     string `json:"name"`
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
}

func (f *SignUp) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Name, rule.Required, rule.Max(255)),
		rule.Field(&f.Email, rule.Required, rule.Email, model.Unique[models.User]()),
		rule.Field(&f.Password, rule.Required, rule.Min(8), hash.Password, rule.Confirmed),
	)
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[SignUp]()
	if err != nil {
		return web.Fail(err)
	}

	hashed, err := hash.Make(r, form.Password)
	if err != nil {
		return web.Fail(err)
	}

	user := models.User{Name: form.Name, Email: form.Email, Password: hashed}
	if err := model.Create(r, &user); err != nil {
		return web.Fail(err)
	}

	if err := event.Dispatch(r, auth.Registered[models.User]{User: user}); err != nil {
		return web.Fail(err)
	}

	if err := auth.Login(r, &user, false); err != nil {
		return web.Fail(err)
	}

	return web.RedirectRoute("dashboard")
}
```

存储密码前先对其进行[哈希值](hashing.md)，确保明文不会写入数据库。密码过长而无法计算哈希时，`hash.Password`规则会让校验失败，因此用户会在密码字段旁看到校验错误，无须跳转到错误页面。

在 PostgreSQL 和 SQLite 上，文本比较区分大小写，因此在注册或登录期间`Taylor@example.com`和`taylor@example.com`不匹配。添加`transform:"lowercase"`可以在`model.Unique`和`auth.Attempt`运行之前标准化电子邮件地址。要了解更多信息，请查看验证指南的[转换输入字段](validation.md#transforming-input-fields)部分。

<a name="handling-a-failed-login-yourself"></a>
### 自行处理登录失败

如果你想自己处理登录失败的情况，请在用户登录之前调用`auth.Validate`。如果邮件和密码匹配，则`Validate`返回用户，如果不匹配，则返回`nil`。它不会让用户登录。只有`auth.Attempt`和`auth.AttemptThrottled`调度`LoginFailed`事件。

由于`auth.Login`立即让用户登录，如果启用了[双因素认证](two-factor-authentication.md)，请调用`auth.LoginWithTwoFactor`询问密码。

例如，假设你的`users`表有一个可为空的`suspended_at`列，你的`User`将其保存在`SuspendedAt *time.Time`字段中。`Login`表单[上面](#attempting-a-login)的处理函数会记录失败的尝试，并通知暂停的用户其账户被锁定的原因：

```go
import (
	"log/slog"

	"go.laravel.com/auth"
	"go.laravel.com/web"

	"app/models"
)

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	user, err := auth.Validate[models.User](r, form.Email, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil {
		slog.InfoContext(r, "failed login", "email", form.Email)

		return web.Invalid("email", "These credentials do not match our records.")
	}
	if user.SuspendedAt != nil {
		return web.Invalid("email", "This account has been suspended.")
	}

	if err := auth.LoginWithTwoFactor(r, user, form.Remember); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/dashboard")
}
```

<a name="retrieving-the-logged-in-user"></a>
## 检索登录用户

在处理函数中，使用您的用户类型调用`r.User`来检索登录用户，或者调用`nil`来获取访客：

```go
package dashboard

import (
	"go.laravel.com/inertia"
	"go.laravel.com/web"

	"app/models"
)

func Show(r *web.Request) *web.Response {
	user := r.User[models.User]()

	return inertia.Render("Dashboard", inertia.Props{"name": user.Name})
}
```

在受[`Authenticate`](#protecting-routes)保护的路由中，用户不会为 nil。会话中间件会在处理函数执行前加载一次用户，因此`r.User`不返回错误，同一请求内的所有调用共享这次查询结果。

处理函数下面的代码从`ctx`和`auth.User`读取用户，因此不需要用户作为参数。在访客也可以看到的页面上，检查是否为零：

```go
package dashboard

import (
	"context"

	"go.laravel.com/auth"

	"app/models"
)

func greeting(ctx context.Context) string {
	if user := auth.User[models.User](ctx); user != nil {
		return "Welcome back, " + user.Name
	}

	return "Welcome"
}
```

处理函数会调用`greeting(r)`。相同的调用在[监听器](events.md)中工作，其中`auth.User`返回调度事件的用户。新应用程序将`auth.User`包裹在`models.CurrentUser`、`models/user.go`中，因此读取用户的代码不会重复括号中的类型：

```go
func CurrentUser(ctx context.Context) *User {
	return auth.User[User](ctx)
}
```

当您只需要知道某人是否登录，不需要用户时，拨打`auth.Check`。 `auth.ID`以文本形式返回登录用户的 ID，或`""`返回访客：

```go
if auth.Check(r) {
	// The user is logged in...
}

if id := auth.ID(r); id != "" {
	// ...
}
```

两者也都采用上下文，因此它们在[中间件](middleware.md)和您的处理函数调用的代码中工作。

您的页面布局通常也会向用户显示，例如在导航栏中。您可以将`bootstrap/app.go`中`share`函数中的登录用户共享给每个 Inertia 页面，作为`auth.user`属性，这样每个处理函数就不会传入它。要了解更多信息，请查看 Inertia 指南中的[共享数据](inertia.md#shared-data)部分。在[视图](templates.md)中，`user`函数返回登录用户，如[用户和能力](templates.md#users-and-abilities)中模板指南部分所述。

一个[队列任务](queues.md)，一个命令，一个计划任务没有登录用户，所以`auth.User`在那里发生panic。相反，将任务分配给它在[模型场](queues.md#models-in-jobs)中所代表的用户。如果任务运行从上下文中读取登录用户的代码，例如记录谁发布帖子的监听器，请使用`auth.WithUser`登录用户。它返回用户登录的上下文的副本，因此`auth.User`、`auth.Check`和`auth.Authorize`就像它们在请求中一样工作：

```go
package jobs

import (
	"context"

	"go.laravel.com/auth"

	"app/models"
	"app/posts"
)

type PublishPost struct {
	Author models.User `queue:"model"`
	Post   models.Post `queue:"model"`
}

func (j PublishPost) Handle(ctx context.Context) error {
	ctx = auth.WithUser(ctx, &j.Author)

	return posts.Publish(ctx, &j.Author, &j.Post)
}
```

这里`app/posts`代表以作者为论点的[自己的包](structure.md#adding-your-own-packages)。

<a name="protecting-routes"></a>
## 保护路由

`auth.Authenticate`中间件只允许登录用户通过。将其附加到路由文件中的一组路由：

```go
package routes

import (
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/routing"

	"app/handlers/dashboard"
	"app/handlers/settings"
)

func Web(route *routing.Router, cfg *config.Config) {
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/dashboard", dashboard.Show).Name("dashboard")
		route.Get("/settings", settings.Show)
	})
}
```

<a name="redirecting-guests"></a>
### 重定向未登录用户

`Authenticate`将客人发送至名为[`login`](#naming-pages)的路由。如果访客正在访问带有`GET`的页面，则`Authenticate`会将该页面的 URL 存储在会话中，因此`auth.RedirectIntended`可以在登录后将其发送到那里。需要 JSON 的请求或没有`login`路由的应用程序会收到`401`。

处理函数或表单还可以通过失败并显示`auth.ErrUnauthenticated`将访客发送到登录页面。

<a name="pages-for-guests-only"></a>
### 仅供访客使用的页面

`auth.RedirectIfAuthenticated`中间件将登录用户发送到名为`dashboard`、或者`home`、或者`/`的路由。将其用于仅限访客的页面，例如登录页面：

```go
route.Middleware(auth.RedirectIfAuthenticated{}).Group(func(route *routing.Router) {
	route.Get("/login", sessions.Create).Name("login")
	route.Post("/login", sessions.Store)
})
```

<a name="logging-out"></a>
## 注销

如需注销用户，请拨打`auth.Logout`。它会删除会话的数据，为会话提供新的 ID 和 CSRF 令牌，并在每个设备上注销用户的“记住我”cookie：

```go
import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/web"
)

func Destroy(r *web.Request) *web.Response {
	if err := auth.Logout(r); err != nil {
		return web.Fail(err)
	}

	inertia.ClearHistory(r)

	return web.Redirect("/")
}
```

注销后，浏览器的后退按钮仍然可以显示用户登录时看到的页面。[Inertia](inertia.md#history-encryption)，在`bootstrap/app.go`中的`inertia.Middleware`中打开历史记录加密，并在用户注销时调用`inertia.ClearHistory`，如上。然后后退按钮无法恢复这些页面：

```go
m.Web.Append(inertia.Middleware{
	Share:          share,
	ErrorPage:      "Error",
	EncryptHistory: true,
})
```

<a name="logging-out-the-current-device"></a>
### 退出当前设备

如需仅让用户退出当前设备，请拨打`auth.LogoutCurrentDevice`。与`auth.Logout`一样，它清除会话，为会话提供新的 ID 和 CSRF 令牌，并删除该浏览器的“记住我”cookie，但用户在其他设备上的“记住我”cookie 继续工作：

```go
if err := auth.LogoutCurrentDevice(r); err != nil {
	return web.Fail(err)
}
```

<a name="logging-out-other-devices"></a>
### 注销其他设备

如果用户忘记在共享计算机上注销，他们可以从他们正在使用的设备上注销其他会话。询问他们当前的密码并将其传递给`auth.LogoutOtherDevices`：

```go
import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type LogoutOtherDevices struct {
	Password string `json:"password"`
}

func (LogoutOtherDevices) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

func (f *LogoutOtherDevices) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Password, rule.Required))
}

func LogoutOthers(r *web.Request) *web.Response {
	form, err := r.Validate[LogoutOtherDevices]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.LogoutOtherDevices(r, form.Password); err != nil {
		return web.Fail(err)
	}

	inertia.Flash(r, "status", "You're logged out on your other devices.")

	return web.Back()
}
```

如果密码不正确，Laravel 在`password`上返回验证错误。否则，Laravel 会使用户的其他会话和“记住我”cookie 失效。这并不撤销[个人访问令牌](api-authentication.md)。

<a name="password-confirmation"></a>
## 密码确认

在构建应用时，你可能会执行敏感操作，要求用户在继续之前确认其密码，例如查看恢复码、更新计费设置或删除其账户。为了保护这些路由，请将`auth.RequirePassword`附加到`routes/web.go`中，并将确认表单本身保留在该组之外：

```go
route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
	route.Get("/confirm-password", password.Show).Name("password.confirm")
	route.Post("/confirm-password", password.Confirm).Middleware(middleware.ThrottlePerMinute(5))
})

route.Get("/settings/security", security.Show).Middleware(auth.RequirePassword{})
```

`auth.RequirePassword`将访客引导至登录页面。如果登录用户在过去三个小时内未确认其密码，Laravel 会将其重定向到名为`password.confirm`的路由。期望 JSON 的请求会收到`423`响应。

在`http/handlers/password/password.go`中，显示一个带有`password`字段的表单。当用户提交后，调用`auth.ConfirmPassword`并将其重定向到他们最初请求的页面：

```go
package password

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

func Show(r *web.Request) *web.Response {
	return inertia.Render("Auth/ConfirmPassword", inertia.Props{})
}

type ConfirmPassword struct {
	Password string `json:"password"`
}

func (ConfirmPassword) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

func (f *ConfirmPassword) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Password, rule.Required))
}

func Confirm(r *web.Request) *web.Response {
	form, err := r.Validate[ConfirmPassword]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.ConfirmPassword(r, form.Password); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntendedRoute("dashboard")
}
```

如果密码不正确，Laravel 对`password`返回验证错误；否则，它会记住会话中的确认。如需比默认三小时更频繁地要求确认，请传递一个持续时间，例如`auth.RequirePassword{Within: 15 * time.Minute}`。

如果用户填写表单时确认过期，则当浏览器包含你网站上的`Referer`时，`auth.RedirectIntended`会将其发送回表单，或者退回到你提供的路由。Laravel 不会重放原始表单提交，因此用户需要再次提交表单。

测试中，将`PasswordConfirmed`链接到`ActingAs`即可访问受保护的路由，无需先提交确认表：

```go
client.ActingAs(&user).PasswordConfirmed().Get("/settings/security").AssertOK()
```

<a name="changing-a-password"></a>
## 更改密码

如需更改已登录用户的密码，请拨打`auth.UpdatePassword`。它对密码进行哈希处理，存储哈希值，并使当前设备保持登录状态。还要求提供当前密码，因此发现用户笔记本电脑未锁定的人无法接管该帐户：

```go
import (
	"go.laravel.com/auth"
	"go.laravel.com/hash"
	"go.laravel.com/inertia"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type UpdatePassword struct {
	CurrentPassword string `json:"current_password"`
	Password        string `json:"password"`
}

func (UpdatePassword) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

func (f *UpdatePassword) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.CurrentPassword, rule.Required, auth.CurrentPassword),
		rule.Field(&f.Password, rule.Required, rule.Min(8), hash.Password, rule.Confirmed),
	)
}

func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdatePassword]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.UpdatePassword(r, form.Password); err != nil {
		return web.Fail(err)
	}

	inertia.Flash(r, "status", "Password updated.")

	return web.Back()
}
```

表单的[`Authorize`](validation.md#authorizing-the-request)方法在表单验证之前将访客发送到登录页面，`hash.Password`将密码保存在bcrypt[读](hashing.md#password-length)中。

更改密码会使用户退出所有其他会话和“记住我”cookie，包括攻击者正在使用的任何cookie。每当存储的哈希发生更改时，即使您以其他方式（例如通过命令）存储它，也会发生这种情况。

<a name="stateless-authentication"></a>
## 无状态认证

对于大多数移动应用和集成，你只需要[个人访问令牌](api-authentication.md)即可。如果你的应用已经发布了自己的凭据，你可以编写一个请求守卫。请求守卫是一种检查传入`*web.Request`并返回匹配用户的功能，如果请求无法通过身份认证则返回`auth.ErrUserNotFound`。

存储每个 API 令牌的哈希值，而不是 API 令牌本身，因此泄漏的数据库不会泄漏工作令牌。对于长随机令牌来说，SHA-256 哈希就足够了，并且与 bcrypt 哈希不同，数据库可以通过它查找一行。例如，假设您的`users`表有一个`api_token`列，用于保存 SHA-256 哈希值。该守卫在`handlers/apitokens/apitokens.go`中从`Authorization: Bearer`标头读取 API 令牌：

```go
package apitokens

import (
	"crypto/sha256"
	"encoding/hex"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func User(r *web.Request) (*models.User, error) {
	token := r.BearerToken()
	if token == "" {
		return nil, auth.ErrUserNotFound
	}
	sum := sha256.Sum256([]byte(token))

	user, err := model.Query[models.User]().WhereEq("api_token", hex.EncodeToString(sum[:])).First(r)

	return &user, err
}
```

要使用守卫保护路由，请使用`auth.Via`，它会为每个请求运行它：

```go
func API(route *routing.Router, cfg *config.Config) {
	route.Middleware(auth.Via(apitokens.User)).Get("/me", users.Me)
}
```

如果守卫没有发现用户，则请求将获取`Authenticate`为访客提供的内容：API 路由上的`401`。否则，`r.User`、`auth.Can`和其他函数将在处理函数中返回守卫的用户：

```go
func Me(r *web.Request) *web.Response {
	return web.JSON(r.User[models.User]())
}
```

请求守卫无需会话即可工作。当自定义守卫验证无状态请求时，`Login`、`Attempt`、`Logout`、`LogoutCurrentDevice`和`UpdatePassword`返回错误。Laravel 的内置[个人访问令牌](api-authentication.md)还允许用户无需会话即可更改密码。

<a name="fallback-guards"></a>
### 备用认证守卫

要在同一路由上接受多个守卫请求，请连锁`.Or`。Laravel 按顺序尝试守卫并使用找到的第一个用户：

```go
route.Middleware(auth.Via(apitokens.User).Or(devicetokens.User)).
	Get("/items", items.Index)
```

要在没有请求守卫匹配时退回到会话守卫，请链接`.OrSession()`。由于会话回退会读取会话，因此请在具有会话的路由上使用它，例如启用了`web`组的路由或启用了`m.StatefulAPI`的`api`路由。在 API 路由上，只要请求包含`Authorization`请求头，Laravel 就会忽略会话 cookie。请注意，在`web`路由上，`ValidateCSRFToken`在路由中间件之前运行，因此来自非浏览器令牌客户端的状态更改（`POST`、`PUT`、`PATCH`、`DELETE`）请求需要 CSRF 处理或单独的无状态`api`路由：

```go
route.Middleware(auth.Via(apitokens.User).OrSession()).
	Get("/me", users.Me)
```

<a name="optional-authentication"></a>
### 可选认证

为了允许客人通过公共路由，在存在凭证时定制其响应，链`.Optional()`。在无状态路由上，`r.User`和`auth.User`然后为客人返回`nil`，而不是因为缺少身份认证中间件而 panic。如果没有`.OrSession()`，`.Optional()`即使在`web`路由上也会忽略会话 cookie；链`.OrSession().Optional()`（无论顺序）尝试请求守卫，然后是会话守卫，并且仍然允许客人：

```go
// Bearer token or guest (stateless API route)...
route.Middleware(auth.Via(apitokens.User).Optional()).
	Get("/posts", posts.Index)

// Bearer token, browser session, or guest (web route)...
route.Middleware(auth.Via(apitokens.User).OrSession().Optional()).
	Get("/feed", feed.Index)
```

<a name="events"></a>
## 事件

你可能想要记录用户登录的时间或在他们重置密码时通知他们。例如，要记录每次登录而不记录用户发出的每个请求，请在`listeners/listeners.go`中将`auth.LoggedIn[models.User]`替换为[注册一个监听器](events.md#registering-listeners)：

```go
package listeners

import (
	"context"
	"log/slog"

	laravel "go.laravel.com"
	"go.laravel.com/auth"

	"app/models"
)

var All = []laravel.Listener{
	laravel.Listen(func(ctx context.Context, e auth.LoggedIn[models.User]) error {
		slog.InfoContext(ctx, "User logged in", "user_id", e.User.ID)

		return nil
	}),
}
```

Laravel 在`auth`包中提供以下事件。对于携带用户的事件，请将`U`替换为你的用户类型：

| 活动 | 发送时间 |
| --- | --- |
| `AttemptingLogin` | `Attempt`或`AttemptThrottled`即将检查凭证。|
| `CredentialsValidated[U]` | `Attempt`、`AttemptThrottled`或`Validate`在用户登录之前发现凭据有效。|
| `CurrentDeviceLoggedOut[U]` | `LogoutCurrentDevice`注销用户。|
| `EmailVerified[U]` | `VerifyEmail`验证之前未验证的地址。|
| `LoggedIn[U]` | `Login`、`LoginWithTwoFactor`、`Attempt`或`AttemptThrottled`让用户登录，或者“记住我”cookie 将他们重新登录。|
| `LoggedOut[U]` | `Logout`注销用户。|
| `LoginFailed[U]` | `Attempt`或`AttemptThrottled`失败，因为凭据错误。|
| `LoginThrottled` | 密码检查超出登录限制。|
| `OtherDevicesLoggedOut[U]` | `LogoutOtherDevices`或`UpdatePassword`用户在其他设备上注销。|
| `PasswordReset[U]` | `ResetPassword`使用有效令牌重置密码。|
| `PasswordResetLinkSent[U]` | Laravel 将重置邮件排队或你的自定义发件人成功。|
| `PasswordUpdated[U]` | `UpdatePassword`修改密码。|
| `RecoveryCodesGenerated[U]` | Laravel 在设置或更换设置时生成恢复码。|
| `RecoveryCodeUsed[U]` | 恢复码完成登录。`Remaining`告诉你还剩多少个密码。|
| `Registered[U]` | 你的注册处理函数在创建账户后调度此事件。|
| `TwoFactorChallenged[U]` | 登录需要第二个因素。|
| `TwoFactorDisabled[U]` | 用户删除其身份验证器。|
| `TwoFactorEnabled[U]` | 用户确认双因素设置。|
| `TwoFactorFailed[U]` | Laravel 登录时拒绝无效或已使用的代码。|
| `TwoFactorThrottled[U]` | 用户在登录或设置期间超出了代码尝试限制。|
| `UserAuthenticated[U]` | 请求从会话或个人访问令牌加载其用户，或者`Login`、`Attempt`或`AttemptThrottled`登录用户。|

<a name="dispatching-the-registered-event"></a>
### 派发 `Registered` 事件

你的应用决定用户何时注册。在你的[注册处理函数](#logging-in-a-user-you-already-have)中，在创建用户之后、调用`auth.Login`之前调度`Registered`。与身份认证期间分派的事件 Laravel 不同，来自你[派遣自己](events.md)事件的监听器的错误将返回到你的处理函数：

```go
if err := event.Dispatch(r, auth.Registered[models.User]{User: user}); err != nil {
	return web.Fail(err)
}
```

<a name="event-payloads-and-listener-behavior"></a>
### 事件数据与监听器行为

对于登录和安全审核监听器，多个事件与用户一起携带附加字段：

- `LoggedIn`包括`e.Remember`，当用户在登录时选中“记住我”以及当记住 cookie 将其重新登录时，即为`true`。要区分这些情况，请在请求中选中[`auth.ViaRemember`](#remembering-users)。当用户启用[双因素认证](two-factor-authentication.md)时，密码匹配后会触发`CredentialsValidated`，因此请等待`LoggedIn`后再记录完成的登录。
- `AttemptingLogin`、`LoginFailed`和`LoginThrottled`包括`e.Login`（提交的邮箱地址或用户名，而不是密码）。`LoginFailed`还包括`e.User`（如果没有找到匹配的用户，则为`nil`），并且受限制的尝试会用`e.IP`和`e.RetryAfter`而不是`AttemptingLogin`和`LoginFailed`触发`LoginThrottled`。
- `TwoFactorThrottled`包括`e.User`和`e.RetryAfter`，它告诉你用户必须等待多长时间才能重试。Laravel 在阻止尝试时不检查代码或调度`TwoFactorFailed`。

Laravel[报告](errors.md#reporting-errors)即使监听器运行[事务提交后](events.md#database-transactions)，监听器错误也不会中断身份认证，并且如果事务回滚，则丢弃挂起的事件。在测试中使用[请求守卫](#stateless-authentication)或`ActingAs`验证用户不会调度登录事件。

<a name="testing"></a>
## 测试

要以登录用户身份发送测试请求，请在测试客户端上使用`ActingAs`：

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/tests"
)

func TestTheDashboardGreetsTheUser(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Get("/dashboard").AssertOK().AssertSee("Hello, " + user.Name)
}
```

`ActingAs`也适用于[请求认证守卫](#stateless-authentication)保护的路由，无需运行守卫。

新应用中的[`User`工厂](factories.md)创建一个用户，密码为`password`。要测试日志记录本身，请使用工厂创建一个用户并将其凭据发布到您的登录路径。客户端保留响应的 cookie 以及会话，以用于下一个请求：

```go
import "net/url"

func TestUsersCanLogIn(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.Post("/login", url.Values{"email": {user.Email}, "password": {"password"}}).
		AssertRedirect("/dashboard").
		AssertAuthenticatedAs(&user)

	client.Get("/dashboard").AssertOK()
}
```

`AssertAuthenticated`在请求完成后检查会话是否有登录用户，`AssertAuthenticatedAs(&user)`检查哪个用户，`AssertGuest`检查是否没有（例如，在登录失败后）。要检查登录是否记住了用户，请使用`AssertCookiePresent("remember_web")`。

> [!NOTE]
> 身份认证断言以会话为准，而`ActingAs`模拟登录时不会写入会话。因此，用`ActingAs`发送的请求在这些断言中仍被视作访客请求，除非处理函数实际执行了登录。

要测试受[`auth.RequirePassword`](#password-confirmation)保护的路由而不先提交确认表，请将`PasswordConfirmed`链接到`ActingAs`：

```go
func TestUsersCanViewSecuritySettings(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).PasswordConfirmed().Get("/settings/security").AssertOK()
}
```
