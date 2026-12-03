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
    - [注销其他设备](#logging-out-other-devices)
- [更改密码](#changing-a-password)
- [无状态认证](#stateless-authentication)
- [测试](#testing)

<a name="introduction"></a>
## 简介

Laravel 的会话认证支持校验密码、通过[会话](session.md)和“记住我”Cookie 保持登录状态、[重置忘记的密码](passwords.md)以及[验证电子邮件地址](verification.md)。页面和表单由应用自行提供。要支持 Google、GitHub 或 Microsoft 登录，请参阅[社交登录指南](social-login.md)。

身份验证通过中间件和一组用户查询进行。 `auth.Session`中间件从`web`路由上的会话 cookie 中识别每个请求的用户，而查询从存储（通常是您的`users`表）加载该用户。对于发送令牌而不是会话cookie的API客户端，您可以编写[请求认证守卫](#stateless-authentication)。

一旦身份验证确定了用户是谁，[授权](authorization.md)就决定他们可以执行哪些操作。

<a name="setting-up"></a>
## 设置

新应用程序包括`User`模型、`users`表的迁移以及`bootstrap/app.go`中的会话中间件，同时将登录、注册和注销路由留给您的应用程序。下面的部分将介绍每个部分，以便您可以自定义它们，例如通过用户名而不是电子邮件登录用户。

<a name="your-user-type"></a>
### 您的用户类型

您的用户是一个带有`ID`的[模型](models.md)、一个保存密码[哈希](hashing.md)的`Password`和一个`RememberToken`。 Laravel 按名称读取这些字段。新应用中的`User`模型，在`models/user.go`中，看起来像这样：

```go
package models

import "time"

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

如果您需要将特定帐户保留在您的申请之外，例如暂停的用户，您可以[自己寻找用户](#finding-users-yourself)或在[登录](#handling-a-failed-login-yourself)期间检查其帐户状态。

一个应用程序对于一种用户类型有一个`auth.Session`个中间件。对于管理员等角色，请将角色存储在`User`模型中，并在[能力](authorization.md)中检查。

<a name="finding-users-yourself"></a>
### 自定义用户查找逻辑

Laravel 找到登录的用户，在每个请求上加载登录的用户，并用`auth.ModelUsers`存储新密码，这会读取和写入您的用户模型的表。如果您需要自定义这些查询，例如阻止暂停的帐户登录，请编写一个嵌入`auth.ModelUsers`的类型并替换您需要的方法。例如，如果您的`users`表有一个可以为空的`suspended_at`列，那么`models/users.go`中的这种类型会排除已暂停的帐户：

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

	return auth.Found(&user, err)
}

func (Users) FindForLogin(ctx context.Context, email string) (*User, error) {
	user, err := model.Query[User]().WhereNull("suspended_at").Where("email", "=", email).First(ctx)

	return auth.Found(&user, err)
}
```

然后将类型注册到`bootstrap/app.go`中，并以你的用户类型作为类型参数：

```go
Users: []laravel.UserProvider{laravel.Users[models.User](models.Users{})},
```

然后，Laravel 在找到用户的任何地方都使用您的类型：通过`auth.Session`登录，通过[请求认证守卫](#stateless-authentication)、[密码重置](passwords.md)和[邮箱验证](verification.md)验证路由。已登录的暂停用户将在下一个请求时注销。

<a name="naming-pages"></a>
### 命名页面

Laravel 需要知道哪些路由服务于一些核心身份验证页面，因此它可以将访客重定向到您的登录表单并构建密码重置和电子邮件验证链接。 Laravel 通过其[路由名称](routing.md#named-routes)找到每个页面，因此为您的应用程序提供具有以下名称的路由：

| 路由名称 | 页面 | 谁将用户发送到那里 |
| --- | --- | --- |
| `login` | 登录页面 | [`Authenticate`](#redirecting-guests)，给客人 |
| `dashboard`，否则`home` | 登录用户的家 | [`RedirectIfAuthenticated`](#pages-for-guests-only)，针对已登录用户 |
| `password.reset` | 设置新密码的表单 | 链接在[密码重置电子邮件](passwords.md#sending-reset-links) |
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

限制您的登录处理函数，使攻击者无法每分钟尝试数千个密码。要仅对失败的尝试进行计数并在用户登录后清除计数器，请在调用`auth.Attempt`之前检查[速率限制](rate-limiting.md#counting-only-some-attempts)，并仅在失败时调用`rate.Hit`：

```go
package sessions

import (
	"errors"
	"strings"

	"go.laravel.com/auth"
	"go.laravel.com/rate"
	"go.laravel.com/web"
)

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	limit := rate.PerMinute(5)
	key := "login:" + strings.ToLower(form.Email) + "|" + r.IP()

	if _, err := rate.Check(r, key, limit); err != nil {
		if tooMany, ok := errors.AsType[*rate.TooManyAttemptsError](err); ok {
			return web.Fail(tooMany.On("email", "Too many login attempts. Please try again later."))
		}

		return web.Fail(err)
	}

	if err := auth.Attempt(r, form.Email, form.Password, form.Remember); err != nil {
		_, _ = rate.Hit(r, key, limit)

		return web.Fail(err)
	}

	_ = rate.Clear(r, key)

	return auth.RedirectIntendedRoute("dashboard")
}
```

<a name="remembering-users"></a>
### 记住用户

许多应用程序在其登录表单上显示“记住我”复选框。将复选框的值传递给`Attempt`作为其最后一个参数：

```go
if err := auth.Attempt(r, form.Email, form.Password, form.Remember); err != nil {
	return web.Fail(err)
}
```

记住的用户会获得一个加密的 cookie`remember_web`，有效期为 400 天。他们的会话过期后，cookie 会在他们下次访问时再次将他们登录。

<a name="logging-in-a-user-you-already-have"></a>
### 使用已有用户对象登录

要在不检查密码的情况下登录用户（例如注册后立即登录），请将其传递给`auth.Login`。最后一个参数表示是否记住它们：

```go
package registrations

import (
	"go.laravel.com/auth"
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

`Attempt`呼叫`auth.Validate`，然后呼叫`auth.Login`。当您想确定登录失败会执行什么操作时，请自行调用这两个函数。 `Validate`返回邮箱和密码匹配的用户，但不登录，否则返回nil。

例如，假设您的`users`表有一个可为空的`suspended_at`列，您的`User`将其保存在`SuspendedAt *time.Time`字段中。此处理函数针对`Login`表单[上面](#attempting-a-login)，记录失败的尝试并告诉暂停的用户无法登录的原因：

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

	if err := auth.Login(r, user, form.Remember); err != nil {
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

`auth.RedirectIfAuthenticated`中间件将登录用户发送到名为`dashboard`、或者`home`、或者`/`的路由。将其用于只有访客需要的页面，例如登录页面：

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

<a name="logging-out-other-devices"></a>
### 注销其他设备

在共享计算机上保持登录状态的用户可能希望从自己的设备中注销。要使用户退出其他会话而不退出其所在的设备，请确认其当前密码并将其传递给`auth.UpdatePassword`：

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

func (f *LogoutOtherDevices) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Password, rule.Required, auth.CurrentPassword))
}

func LogoutOthers(r *web.Request) *web.Response {
	form, err := r.Validate[LogoutOtherDevices]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.UpdatePassword(r, form.Password); err != nil {
		return web.Fail(err)
	}

	inertia.Flash(r, "status", "You're logged out on your other devices.")

	return web.Back()
}
```

当字段与登录用户的密码不匹配时，[`auth.CurrentPassword`](validation.md#current-password)规则将拒绝该表单。

在底层，Laravel 在每个会话中存储用户密码哈希的签名指纹和“记住我”cookie，并在每个请求时检查它。 Bcrypt 每次对密码进行哈希处理时都会生成一个新的随机盐，因此即使对于相同的密码，`UpdatePassword`也会存储不同的哈希值。 Laravel 为当前设备提供新的指纹，因此它保持登录状态，而其他所有设备的会话和“记住我”cookie 无法检查其下一个请求并被注销。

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

API 客户端（例如移动应用程序或其他服务器）通常使用不记名令牌、API 密钥标头或签名凭据（而不是会话 cookie）对每个请求进行身份验证。要验证这些无状态请求，请编写请求防护。请求防护是一种检查传入请求并返回匹配用户的功能，或者当请求无法验证时返回`nil`。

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
		return nil, nil
	}
	sum := sha256.Sum256([]byte(token))

	user, err := model.Query[models.User]().Where("api_token", "=", hex.EncodeToString(sum[:])).First(r)

	return auth.Found(&user, err)
}
```

要使用守卫保护路由，请使用`auth.Via`，它会为每个请求运行它：

```go
func API(route *routing.Router, cfg *config.Config) {
	route.Middleware(auth.Via(apitokens.User)).Get("/me", users.Me)
}
```

如果守卫返回 nil，则请求将获得`Authenticate`为访客提供的内容：API 路由上的`401`。否则，`r.User`、`auth.Can`和其他函数将在您的处理函数中返回守卫的用户：

```go
func Me(r *web.Request) *web.Response {
	return web.JSON(r.User[models.User]())
}
```

请求防护不需要会话，因此它在`api`组中的路由上工作。因为那里没有会话，所以`Attempt`、`Login`、`Logout`和`UpdatePassword`在这些路由上返回错误。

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

`AssertAuthenticated`在请求完成后检查会话是否有登录用户，`AssertAuthenticatedAs(&user)`检查哪个用户，`AssertGuest`检查是否没有登录用户，例如登录失败后。要检查登录是否记住了用户，请使用`AssertCookiePresent("remember_web")`。

> [!NOTE]
> 身份认证断言以会话为准，而`ActingAs`模拟登录时不会写入会话。因此，用`ActingAs`发送的请求在这些断言中仍被视作访客请求，除非处理函数实际执行了登录。
