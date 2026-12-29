# API 认证

- [简介](#introduction)
- [入门](#getting-started)
    - [令牌表](#the-tokens-table)
- [签发令牌](#issuing-tokens)
    - [令牌权限范围](#token-scopes)
    - [令牌有效期](#token-expiration)
- [保护路由](#protecting-routes)
    - [检查权限范围](#checking-scopes)
- [撤销令牌](#revoking-tokens)
    - [清理过期令牌](#pruning-expired-tokens)
- [移动应用认证](#mobile-apps)
    - [退出登录](#logging-out)
- [单页应用认证](#single-page-apps)
    - [登录与 CSRF 防护](#spa-logging-in)
    - [跨子域名共享会话](#sharing-the-session)
- [测试](#testing)

<a name="introduction"></a>
## 简介

Laravel 提供个人访问令牌和基于 Cookie 的会话认证，用于保护 `routes/api.go` 中的路由。无论请求来自移动应用、脚本、第三方集成还是自己的单页应用，都可以复用现有的用户提供者和 `auth.Authenticate` 中间件。

Laravel 借鉴了 GitHub 的个人访问令牌机制。用户无需配置 OAuth，就可以在账户设置页面生成多个 API 令牌。每个令牌可单独限定权限范围，也可以随时单独撤销。所有令牌的哈希值保存在同一张数据库表中，客户端通过 `Authorization: Bearer` 请求头提交令牌。

> [!NOTE]
> 如果应用需要自定义 API 令牌格式、密钥请求头或签名凭据方案，可以注册自定义[请求守卫](authentication.md#stateless-authentication)，按应用的要求验证 API 请求，无需使用 Laravel 内置的个人访问令牌。

<a name="getting-started"></a>
## 入门

要启用个人访问令牌，请在 `bootstrap/app.go` 的 `Middleware` 函数中配置[会话中间件](authentication.md#the-session-middleware)时，将 `m.Tokens` 设为 `true`。令牌认证会自动复用现有的[数据库连接](database.md#configuration)和用户提供者：

```go
Middleware: func(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(auth.Session[models.User]{})
	m.Tokens = true
	m.TokenPrefix = "acme_"
},
```

`TokenPrefix` 是可选字段。设置独特的前缀后，密钥扫描工具就能识别意外提交到仓库的令牌。修改前缀只影响新令牌。

<a name="the-tokens-table"></a>
### 令牌表

接下来，为`personal_access_tokens`表创建[迁移](migrations.md)：

```shell
laravel make:migration create_personal_access_tokens_table
```

将`database/migrations`中生成的文件内容替换为以下代码，然后运行`laravel migrate`：

```go
package migrations

import (
	"context"

	"go.laravel.com/auth"
)

func createPersonalAccessTokensTable(ctx context.Context) error {
	return auth.CreateTokensTable(ctx)
}
```

迁移假定你的用户具有整数 ID。如果你使用 UUID 或不同的表名，你可以写出迁移并调整`user_id`列及其外键以匹配你的用户：

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

func createPersonalAccessTokensTable(ctx context.Context) error {
	return schema.Create(ctx, "personal_access_tokens", func(table *schema.Blueprint) {
		table.ID()

		table.ForeignID("user_id").Index().Constrained().CascadeOnDelete()

		table.String("name")
		table.Char("token").Length(64)
		table.Text("scopes")
		table.Timestamp("last_used_at").Nullable()
		table.Timestamp("expires_at").Nullable().Index()
		table.Timestamp("created_at")
	})
}
```

<a name="issuing-tokens"></a>
## 签发令牌

要让用户从其账户设置页面创建 API 令牌，请在`routes/web.go`中注册`POST`路由，因此创建令牌需要浏览器会话。在处理函数中，将登录用户和令牌名称传递给`auth.CreateToken`：

```go
type CreateToken struct {
	Name string `json:"name"`
}

func (CreateToken) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

func (f *CreateToken) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Name, rule.Required, rule.Max(255)),
	)
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[CreateToken]()
	if err != nil {
		return web.Fail(err)
	}

	token, err := auth.CreateToken(r, models.CurrentUser(r), form.Name)
	if err != nil {
		return web.Fail(err)
	}

	inertia.Flash(r, "plain_text_token", token.PlainText())

	return web.Back()
}
```

调用`auth.CreateToken`会给你一个指向`auth.NewAccessToken`的指针，其`PlainText()`方法返回标记字符串，其`Token`字段保存存储的`auth.PersonalAccessToken`。使用[`inertia.Flash`](inertia.md#flash-data)闪烁纯文本标记可以让你的设置页面在模式或横幅中显示一次，而不将其存储在浏览器历史记录中。

Laravel 只保存凭据的 SHA-256 哈希值。只有 `auth.NewAccessToken` 会提供明文，请提醒用户在离开页面前复制并妥善保存令牌。

<a name="token-scopes"></a>
### 令牌权限范围

个人访问令牌默认拥有所有权限。要限制令牌的权限范围，请在创建时传入 `auth.WithScopes(...)`：

```go
token, err := auth.CreateToken(r, models.CurrentUser(r), form.Name,
	auth.WithScopes("orders:read"),
)
if err != nil {
	return web.Fail(err)
}
```

权限范围的名称由你定义，可直接在路由上或在需要权限的处理函数和策略中[检查这些权限](#checking-scopes)。

账户设置页面通常会用复选框列出可用的权限范围，让用户选择授予新令牌的权限。将用户提交的列表传给 `auth.WithScopes` 前，务必对照应用允许的权限范围逐项验证：

```go
type CreateToken struct {
	Name   string   `json:"name"`
	Scopes []string `json:"scopes"`
}

func (CreateToken) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

func (f *CreateToken) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Name, rule.Required, rule.Max(255)),
		rule.Field(&f.Scopes, rule.Required, rule.Min(1),
			rule.Each(rule.Required, rule.Distinct,
				rule.In("orders:read", "orders:create", "orders:delete"))),
	)
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[CreateToken]()
	if err != nil {
		return web.Fail(err)
	}

	token, err := auth.CreateToken(r, models.CurrentUser(r), form.Name,
		auth.WithScopes(form.Scopes...),
	)
	if err != nil {
		return web.Fail(err)
	}

	inertia.Flash(r, "plain_text_token", token.PlainText())

	return web.Back()
}
```

<a name="token-expiration"></a>
### 令牌有效期

默认情况下，令牌在被撤销前一直有效，即使用户修改或重置了密码也不例外。临时集成可以在创建令牌时指定有效期。例如，以下令牌允许用户在 30 天内导入订单：

```go
token, err := auth.CreateToken(r, models.CurrentUser(r), "Trial import",
	auth.WithScopes("orders:create"),
	auth.ExpiresIn(30*24*time.Hour),
)
if err != nil {
	return web.Fail(err)
}
```

<a name="protecting-routes"></a>
## 保护路由

要保护 `routes/api.go` 中的路由，请使用与 Web 路由相同的 `auth.Authenticate` 中间件：

```go
func API(route *routing.Router, cfg *config.Config) {
	route.Get("/user", me).Middleware(auth.Authenticate{})
}

func me(r *web.Request) *web.Response {
	return web.JSON(models.CurrentUser(r))
}
```

客户端通过 HTTPS 发送请求，并在每个请求的 `Authorization` 请求头中携带令牌：

```shell
curl https://example.com/api/user -H "Authorization: Bearer $TOKEN"
```

Laravel 查找令牌，并通过用户提供者获取其所属用户。只要令牌有效，即可通过 `models.CurrentUser(r)`、`auth.User[models.User](ctx)` 和 `r.User[models.User]()` 获取用户，无需启动会话。Bearer 令牌不会让用户在 `web` 路由上处于登录状态。

当 Laravel 返回 `401` 响应时，客户端可检查 `WWW-Authenticate` 响应头。值为 `Bearer` 表示客户端需要发送令牌。如果令牌无效、已过期或已撤销，该响应头的值为 `Bearer error="invalid_token"`。此时应让用户提供新令牌后再重试。

<a name="checking-scopes"></a>
### 检查权限范围

为令牌分配[权限范围](#token-scopes)后，可以通过 `auth.RequireScopes` 中间件直接在路由上检查权限。例如，允许只读集成查看订单列表，同时禁止其创建订单。使用 `auth.RequireScopes` 要求令牌具备列表中的全部权限，使用 `auth.RequireAnyScope` 则只需具备其中一项：

```go
route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
	route.Get("/orders", orders.Index).
		Middleware(auth.RequireScopes("orders:read"))

	route.Post("/orders", orders.Store).
		Middleware(auth.RequireAnyScope("orders:create", "orders:admin"))
})
```

如果令牌缺少所需权限，Laravel 会返回 `403` 响应，`WWW-Authenticate` 响应头会列出该路由要求的权限范围，例如 `Bearer error="insufficient_scope", scope="orders:read"`。访客访问受权限范围限制的路由时会收到 `401` 响应，其 `WWW-Authenticate` 响应头也会列出相同的权限范围。

你还可以使用`auth.TokenCan(r, ...)`检查已验证用户的单个范围（或使用`auth.TokenCanFor(ctx, user, ...)`检查特定用户），并使用`auth.CurrentToken(r)`检查当前令牌：

```go
if auth.TokenCan(r, "orders:create") {
	// ...
}
```

权限范围只限制令牌可以代表用户执行的操作，仍需通过[授权策略](authorization.md)检查用户本身的权限。对于通过浏览器会话认证的请求，`auth.TokenCanFor(ctx, user, ...)` 始终返回 `true`，因此可以用同一套策略保护 Web 界面和 API 路由：

```go
func UpdateOrder(order *models.Order) auth.Ability[models.User] {
	return func(ctx context.Context, user *models.User) error {
		return auth.Allow(user.ID == order.UserID && auth.TokenCanFor(ctx, user, "orders:update"))
	}
}
```

<a name="revoking-tokens"></a>
## 撤销令牌

可以在用户的设置页面上调用 `auth.Tokens` 列出其令牌：

```go
tokens, err := auth.Tokens(r, models.CurrentUser(r))
if err != nil {
	return web.Fail(err)
}
```

你可以将这些记录传递到 Inertia 页面或 JSON 响应，而无需公开凭据或其哈希值。每条记录包括令牌的 ID、名称、范围以及`created_at`、`last_used_at`和`expires_at`时间戳。Laravel 最多每分钟更新一次`last_used_at`，以便用户可以查看哪些设备仍然处于活动状态。

要撤销单个令牌，请通过登录用户查找它。例如，`web`路由上的`DELETE /tokens/{id}`的处理函数可能如下所示：

```go
func Destroy(r *web.Request) *web.Response {
	if err := auth.Authenticated(r); err != nil {
		return web.Fail(err)
	}

	id, err := r.PathInt("id")
	if err != nil {
		return web.Fail(err)
	}

	token, err := auth.FindToken(r, models.CurrentUser(r), id)
	if err != nil {
		return web.Fail(err)
	}
	if token == nil {
		return web.Abort(404)
	}

	if err := token.Revoke(r); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

如果该 ID 已颁发给其他用户，则`auth.FindToken`返回`nil, nil`，并且处理函数响应`404`。要一次性撤销属于用户的所有令牌，请调用`auth.RevokeAllTokens`：

```go
if _, err := auth.RevokeAllTokens(r, models.CurrentUser(r)); err != nil {
	return web.Fail(err)
}
```

<a name="pruning-expired-tokens"></a>
### 清理过期令牌

令牌一旦过期就会立即失效，但仍会保留在数据库中，直到被删除。`auth:prune-tokens` 命令会删除已过期超过 24 小时的令牌。可以用 `--hours` 调整保留时间，也可以在 `commands/schedule.go` 中[调度](scheduling.md)该命令每天运行：

```go
func Schedule(ctx context.Context, s *schedule.Schedule) {
	s.Command("auth:prune-tokens").Daily()
}
```

<a name="mobile-apps"></a>
## 移动应用认证

你可以让用户使用邮箱地址和密码登录，而不是要求用户将令牌复制到手机上。在`routes/api.go`中注册一条登录路由，在`auth.Authenticate`保护的路由之外；Laravel[限制密码尝试](authentication.md#throttling-login-attempts)为你：

```go
route.Post("/tokens", tokens.Store)
```

应用还应该发送用户在其设置页面上可以识别的名称，例如“Taylor's iPhone”。

由于`auth.Validate`仅检查邮箱地址和密码，因此当你的应用支持[双因素认证](two-factor-authentication.md)时，请包含可选的`Code`字段。如果用户启用了双因素认证并且请求不包含代码，请使用`{"two_factor": true}`进行响应，以便应用可以提示输入身份验证器或恢复码，并使用`code`重新提交请求，你可以使用`auth.VerifyTwoFactor(r, user, form.Code)`进行验证：

```go
type Login struct {
	Email      string `json:"email" transform:"lowercase"`
	Password   string `json:"password"`
	DeviceName string `json:"device_name"`
	Code       string `json:"code"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
		rule.Field(&f.DeviceName, rule.Required, rule.Max(255)),
	)
}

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
		return web.Invalid("email", "These credentials do not match our records.")
	}

	if auth.HasTwoFactor(user) {
		if form.Code == "" {
			return web.JSON(map[string]bool{"two_factor": true})
		}

		if _, err := auth.VerifyTwoFactor(r, user, form.Code); err != nil {
			return web.Fail(err)
		}
	}

	token, err := auth.CreateToken(r, user, form.DeviceName)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"token": token.PlainText()})
}
```

`auth.VerifyTwoFactor` 既会校验动态验证码，也会校验恢复码。校验通过后会将该码标记为已使用。与 Web 端一样，每分钟最多尝试五次。凭据或验证码无效时返回 `422` 验证错误，尝试次数过多时返回 `429`。应用收到令牌后，应将其保存到设备的安全存储中，后续请求以[Bearer 令牌](#protecting-routes)的形式发送。

<a name="logging-out"></a>
### 退出登录

当用户在手机上注销时，仅撤销手机发送的令牌。在受保护的`DELETE /tokens/current`API 路由的处理函数中，使用`auth.CurrentToken(r)`检索当前令牌：

```go
func Destroy(r *web.Request) *web.Response {
	token := auth.CurrentToken(r)
	if token == nil {
		return web.Abort(401)
	}

	if err := token.Revoke(r); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

应用现在可以丢弃其令牌副本。调用`auth.Logout(r)`会结束浏览器会话并需要一个会话，因此请为你的 Web 退出登录路由保留它。

<a name="single-page-apps"></a>
## 单页应用认证

如果你正在构建与 Laravel API 通信的单页应用，例如 Next.js、Nuxt.js、React 或 Vue 前端，则不需要个人访问令牌。相反，你可以使用 Laravel 内置的基于 cookie 的会话身份认证来验证你的前端，该身份认证提供[跨站请求模拟保护](csrf.md)并将身份认证凭据保留在浏览器存储之外。

要允许前端的会话 cookie 验证对`routes/api.go`的请求，请在`bootstrap/app.go`中的`Middleware`函数中将`m.StatefulAPI`设置为`true`。如果只有自己的前端调用 API，则不需要设置`m.Tokens`或创建`personal_access_tokens`表：

```go
Middleware: func(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(auth.Session[models.User]{})
	m.StatefulAPI = true
},
```

通过常用的[登录路由](authentication.md#attempting-a-login)让用户登录，并用 `auth.Authenticate` 保护 API 路由。如果会话过期，受保护的 API 路由会返回 `401` 响应，以便前端将用户重定向到登录页面。

<a name="spa-logging-in"></a>
### 登录与 CSRF 防护

如果你的前端与 Laravel 分开提供服务，而不是由 Laravel`web`路由渲染，则浏览器在提交到你的登录路由时不会有 CSRF cookie。在`routes/web.go`中添加`GET`路由，前端可以先调用该路由来接收`XSRF-TOKEN`cookie：

```go
route.Get("/csrf-cookie", func(*web.Request) *web.Response {
	return web.NoContent()
})
```

配置你的 HTTP 客户端以包含 cookie，并在状态更改请求的`X-XSRF-TOKEN`请求头中发送 URL 解码的`XSRF-TOKEN`cookie 值。使用`fetch`，在提交你的登录凭据之前请求 CSRF cookie，然后在你的 API 请求中包含`credentials: 'include'`：

```js
await fetch('https://api.example.com/csrf-cookie', {
	credentials: 'include',
});

const xsrfToken = decodeURIComponent(
	document.cookie
		.split('; ')
		.find((row) => row.startsWith('XSRF-TOKEN='))
		?.split('=')[1] ?? '',
);

await fetch('https://api.example.com/login', {
	method: 'POST',
	credentials: 'include',
	headers: {
		'Content-Type': 'application/json',
		'X-XSRF-TOKEN': xsrfToken,
	},
	body: JSON.stringify({ email, password }),
});

const orders = await fetch('https://api.example.com/api/orders', {
	credentials: 'include',
}).then((response) => response.json());
```

<a name="sharing-the-session"></a>
### 跨子域名共享会话

如果你的前端和 API 共享源，你可以不设置会话 cookie 的域。对于单独子域上的前端，例如`app.example.com`调用`api.example.com`，通过在`.env`中设置`SESSION_DOMAIN=.example.com`来跨子域共享 cookie。

在`bootstrap/app.go`中，允许确切的前端来源，将`AllowCredentials`设置为`true`，并在[CORS 路径](routing.md#cors)和`api/*`中包含你的登录、注销和`/csrf-cookie`路由：

```go
m.Replace(middleware.HandleCORS{
	Paths:            []string{"api/*", "csrf-cookie", "login", "logout"},
	AllowedOrigins:   []string{"https://app.example.com"},
	AllowCredentials: true,
})
```

> [!WARNING]
> 只在自己控制的子域之间共享 Cookie。每个匹配的子域都会收到会话 Cookie。使用共享主机时，请使用自己的域名，或让前端应用和 API 使用同一主机。

<a name="testing"></a>
## 测试

要测试具有特定范围的令牌可以调用哪些路由，请在[功能测试](testing.md)中使用`ActingAs`和`WithScopes`。测试不需要创建令牌：

```go
func TestTheExportCannotCreateOrders(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).
		WithScopes("orders:read").
		PostJSON("/api/orders", nil).
		AssertForbidden()
}
```

如果没有`WithScopes`，则用户被授予所有范围。
