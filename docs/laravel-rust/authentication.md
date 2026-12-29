# 身份认证

- [简介](#introduction)
- [设置](#setting-up)
    - [您的用户类型](#your-user-type)
    - [注册会话防护](#registering-a-guard)
    - [标记页面](#marking-pages)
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
- [无状态认证](#request-guards)
    - [备用认证守卫](#fallback-guards)
    - [可选认证](#optional-authentication)
- [事件](#events)
    - [调度注册事件](#dispatching-the-registered-event)
    - [事件数据与监听器行为](#event-payloads-and-listener-behavior)
- [测试](#testing)

<a name="introduction"></a>
## 简介

Laravel 提供由[会话](session.md)和“记住我”cookie 以及[密码重置](passwords.md)和[电子邮件验证](verification.md)支持的内置身份验证，同时让您的应用程序控制自己的登录页面和表单。如果您希望用户使用 Google、GitHub 或 Microsoft 登录，请查看[社交登录](social-login.md)指南。

身份认证通过“认证守卫”和“用户提供者”进行。守卫识别每个传入请求的用户，而提供者从存储（通常是你的`users`表）加载该用户。会话守卫在`web`路由上使用 cookie。在`api`路由上，你可以[颁发个人访问令牌或共享你的前端会话](api-authentication.md)条。

一旦身份验证确定了用户是谁，[授权](authorization.md)将决定允许他们执行哪些操作。

<a name="setting-up"></a>
## 设置

新应用程序包括`User`模型、`users`迁移以及在`src/app.rs`中注册的会话防护，同时将登录、注册和注销路由留给您的应用程序。下面的部分将介绍每个部分，以便您可以自定义它们，例如通过用户名而不是电子邮件登录用户。

<a name="your-user-type"></a>
### 您的用户类型

您的用户是派生出`Authenticatable`的[模型](models.md)。派生程序从`id`、`password`和`remember_token`字段中读取用户的 ID、密码哈希和记住令牌。 `src/models/user.rs`中默认的`User`模型是这样的：

```rust
use laravel::auth::{Authenticatable, RememberToken};
use laravel::hash::PasswordHash;
use laravel::model::model;
use laravel::time::Timestamp;

#[model]
#[derive(Authenticatable)]
pub struct User {
    pub id: u64,
    pub name: String,
    pub email: String,
    pub email_verified_at: Option<Timestamp>,
    #[serde(skip)]
    pub password: PasswordHash,
    #[serde(skip)]
    pub remember_token: Option<RememberToken>,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}
```

`PasswordHash`和`RememberToken`都不实现`Serialize`，因此`User`只有在跳过这两个字段后才会编译。这样，密码哈希值和记住令牌都不会泄漏到页面或 JSON 响应中。

用户使用他们的电子邮件地址登录。如需通过其他栏目（例如用户名）登录，请将其字段标记为`#[auth(username)]`。

`users`表需要一个`password`列和一个可为空的`remember_token`列。默认迁移会同时创建：

```rust
tx.schema()
    .create("users", |table| {
        table.id();
        table.string("name");
        table.string("email").unique();
        table.timestamp("email_verified_at").nullable();
        table.string("password");
        table.remember_token();
        table.timestamps();
    })
    .await
```

<a name="registering-a-guard"></a>
### 注册会话防护

会话防护将登录用户的 ID 保留在会话中，并在每次请求时向提供者询问该用户。当你的用户是模型时，提供者是`model::Users`，它通过模型的查询找到他们。在`src/app.rs`中用它注册守卫：

```rust
use laravel::model;

use crate::models::User;

Application::configure()
    .with_auth(|auth, _| {
        auth.session::<model::Users<User>>();
    })
```

`model::Users`通过邮箱地址（或标有`#[auth(username)]`的列）查找用户。如果你需要阻止特定账户访问你的应用（例如，已暂停的用户），你可以在[中间件](middleware.md)中拒绝他们的请求或在[登录](#handling-a-failed-login-yourself)中检查这些权限的账户状态。

应用程序为一种用户类型注册单个会话防护。对于管理员等角色，将角色存储在`User`模型中，并在[策略](authorization.md)中进行检查。

<a name="marking-pages"></a>
### 标记页面

Laravel 需要知道哪些路由服务于一些核心身份验证页面，以便它可以将访客重定向到您的登录表单并生成密码重置或电子邮件验证链接。将每个对应的handler注释为`#[laravel::auth::page(..)]`：

```rust
use laravel::inertia::{self, Page, props};

#[laravel::auth::page(login)]
pub async fn show_login() -> Page {
    inertia::render("Auth/Login", props! {})
}
```

该属性不会更改处理函数，因此您可以照常路由它并链接到它。您不需要标记每一页；仅注释您的应用程序实际使用的（例如，如果您的应用程序不需要电子邮件验证，则省略`verification_notice`和`verify_email`）：

| 属性 | 页面 | 谁将用户发送到那里 |
| --- | --- | --- |
| `#[laravel::auth::page(login)]` | 登录页面 | [`Authenticate`](#redirecting-guests)，给客人 |
| `#[laravel::auth::page(home)]` | 登录用户的主页（例如控制台） | [`RedirectIfAuthenticated`](#pages-for-guests-only)，针对已登录用户 |
| `#[laravel::auth::page(reset_password)]` | 设置新密码的表单 | 链接在[密码重置电子邮件](passwords.md#sending-reset-links) |
| `#[laravel::auth::page(verification_notice)]` | 要求用户验证电子邮件的页面 | [`RequireVerifiedEmail`](verification.md#requiring-a-verified-email)，对于还没有的用户 |
| `#[laravel::auth::page(verify_email)]` | 验证电子邮件的处理函数 | 链接在[验证邮件](verification.md#sending-verification-links) |
| `#[laravel::auth::page(two_factor_challenge)]` | 要求输入代码的表格 | 当用户启用[双因素认证](two-factor-authentication.md)时`attempt`或`login(&user).with_two_factor()` |
| `#[laravel::auth::page(confirm_password)]` | 要求输入当前密码的表单 | [`RequirePassword`](#password-confirmation) |

<a name="logging-users-in"></a>
## 用户登录

用户通过登录页面上的表单登录。表单发布到的处理函数检查用户的电子邮件和密码，然后将用户存储在会话中，以便您的处理函数可以在以后的请求中检索它们。

<a name="attempting-a-login"></a>
### 尝试登录

在该处理函数中，以`Auth<User>`作为参数，并使用表单中的电子邮件和密码调用`attempt`。它找到用户，检查密码，然后登录：

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;

#[laravel::input]
#[validate(anyone)]
pub struct Login {
    #[transform(lowercase)]
    #[validate(required, email)]
    email: String,
    #[validate(required)]
    password: Password,
    #[serde(default)]
    remember: bool,
}

pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    auth.attempt(&form.email, &form.password).remember(form.remember).await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

该表单将其`password`字段声明为`laravel::hash::Password`而不是`String`。 `Password`将纯文本密码保留在日志之外，并且当密码太长而无法哈希时，字段验证将失败。要了解更多信息，请查看哈希指南的[密码字段](hashing.md#password-fields)部分。

当电子邮件或密码错误时，`attempt`返回[验证](validation.md)错误。浏览器返回到带有“这些凭据与我们的记录不匹配”的表单。在`email`字段上，JSON客户端得到`422`。如果`User`标记了字段`#[auth(username)]`，则错误会出现在该字段上，因此请为表单字段指定相同的名称。

成功后，`attempt`重新生成会话ID，将用户存储在会话中，并返回用户。 `Redirect::intended`将用户发送回他们最初尝试访问的URL，然后[`Authenticate`](#redirecting-guests)将他们重定向到登录，回退到您指定的路由。

Laravel 使用 Bcrypt 对密码进行哈希处理。当您提出`BCRYPT_ROUNDS`时，`attempt`会在下次登录时自动使用新的工作因素重新哈希用户的密码，如[哈希](hashing.md#determining-if-a-password-needs-to-be-rehashed)所述。

<a name="throttling-login-attempts"></a>
### 限制登录尝试

为了减慢密码猜测速度，`attempt`和`validate`允许同一[客户端网络](middleware.md#trusting-proxies)每次登录每分钟尝试五次。Laravel 按 IPv4 地址或 IPv6 `/64`网络进行尝试计数。如需更改登录表单的限制，请调用`throttle`：

```rust
use laravel::auth::Auth;
use laravel::prelude::*;
use laravel::rate_limit::Limit;

pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    auth.attempt(&form.email, &form.password)
        .remember(form.remember)
        .throttle(Limit::per_minute(3))
        .await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

Laravel 在检查密码之前对每次尝试进行计数，并在密码匹配时清除计数。一旦用户达到限制，Laravel 会将他们发送回表单，并在登录字段上显示一条消息，告诉他们需要等待多少秒。JSON 客户端收到状态为`429`的相同消息。在此示例中，用户每 20 秒获得一次尝试返回。

该限制忽略邮箱地址或用户名中的大小写、重音符号以及周围的空格。如果你运行多个服务器，请使用[共享缓存](rate-limiting.md#cache-configuration)，以便它们都强制执行相同的限制。

如果用户启用了[双因素认证](two-factor-authentication.md)，Laravel 会将他们重定向到你的二次验证页面，然后使用相同的登录处理函数进行登录。双因素代码有其自己的速率限制，因此开始新登录不会给攻击者带来额外的猜测。

<a name="remembering-users"></a>
### 记住用户

许多应用程序在其登录表单上显示“记住我”复选框。调用`attempt`时将其布尔值传递给`remember`：

```rust
auth.attempt(&form.email, &form.password)
    .remember(form.remember)
    .await?;
```

被记住的用户会收到一个持续 400 天的加密 cookie。他们的会话过期后，cookie 会在他们下次访问时自动让他们重新登录。

要检查当前请求是否通过记住 cookie 而不是现有会话登录用户，请调用`via_remember`：

```rust
if auth.via_remember().await? {
    // The user was authenticated from their remember cookie on this request...
}
```

如果你的应用需要记住的登录名尽快过期，请在`src/app.rs`中注册会话守卫时将 cookie 的生命周期设置为`remember_for`：

```rust
use laravel::time::ToSpan;
use laravel::{Application, model};

use crate::models::User;

Application::configure()
    .with_auth(|auth, _| {
        auth.session::<model::Users<User>>().remember_for(30.days());
    })
```

<a name="logging-in-a-user-you-already-have"></a>
### 使用已有用户对象登录

如果你刚刚注册了用户，你可能希望立即让他们登录。将用户传递到`login`以登录，无需输入密码或双因素代码：

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::model::create;
use laravel::prelude::*;

#[laravel::input]
#[validate(anyone)]
pub struct SignUp {
    #[validate(required, max_length(255))]
    name: String,
    #[transform(lowercase)]
    #[validate(required, email, unique(User::email))]
    email: String,
    #[validate(required, password, confirmed)]
    password: Password,
}

pub async fn sign_up(
    auth: Auth<User>,
    Valid(form): Valid<SignUp>,
) -> laravel::Result<Redirect> {
    let user = create!(User {
        name: &form.name,
        email: &form.email,
        password: &form.password,
    })
    .await?;

    auth.login(&user).await?;

    Ok(redirect!(dashboard::show))
}
```

`create!`为您对密码进行哈希处理，因此纯文本永远不会到达您的数据库。 `login`也取`.remember(true)`。

在 PostgreSQL 和 SQLite 上，文本比较区分大小写，因此在注册或登录期间`Taylor@example.com`和`taylor@example.com`不匹配。添加`#[transform(lowercase)]`可以在`unique(User::email)`和`attempt`运行之前标准化电子邮件地址。要了解更多信息，请查看验证指南的[转换输入字段](validation.md#transforming-input-fields)部分。

<a name="handling-a-failed-login-yourself"></a>
### 自行处理登录失败

如果你想自行处理登录失败，请在`login`之前拨打`validate`。如果邮件和密码匹配，则`validate`方法返回用户；如果不匹配，则返回`None`方法。它不会让用户登录。

由于`login`立即让用户登录，如果启用了[双因素认证](two-factor-authentication.md)，请调用`with_two_factor()`询问密码。

例如，假设您的`users`表有一个可为空的`suspended_at`列。 `Login`表单[上面](#attempting-a-login)的处理函数会记录失败的尝试，并通知暂停的用户其帐户被锁定的原因：

```rust
use laravel::auth::Auth;
use laravel::prelude::*;
use laravel::validation::invalid;

pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    let Some(user) = auth.validate(&form.email, &form.password).await? else {
        tracing::info!(email = form.email, "failed login");

        invalid!(email => "These credentials do not match our records.");
    };

    if user.suspended_at.is_some() {
        invalid!(email => "This account has been suspended.");
    }

    auth.login(&user).with_two_factor().remember(form.remember).await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

<a name="retrieving-the-logged-in-user"></a>
## 检索登录用户

对于需要经过身份验证的用户的处理函数，请提取`Authenticated<User>`，它直接取消引用您的`User`模型：

```rust
use laravel::auth::Authenticated;
use laravel::inertia::{self, Page, props};

pub async fn show(user: Authenticated<User>) -> Page {
    inertia::render("Dashboard", props! { "name" => &user.name })
}
```

如果访客点击了路由，Laravel 会在处理函数运行之前将其重定向到登录页面（或对 JSON 请求响应`401`），匹配[`Authenticate`](#redirecting-guests)中间件。

对于访客和登录用户均可访问的路由，提取`Option<Authenticated<User>>`，对于访客来说是`None`，或者提取`Auth<User>`并调用`auth.user().await?`，返回`Option<User>`：

```rust
use laravel::auth::Auth;
use laravel::inertia::{self, Page, props};

pub async fn home(auth: Auth<User>) -> laravel::Result<Page> {
    let name = auth.user().await?.map(|user| user.name);

    Ok(inertia::render("Home", props! { "name" => name }))
}
```

`Auth<User>`还提供`check()`（返回`bool`）和`id()`（返回`Option<Id>`），并且可以在任何支持提取器的地方工作，包括[中间件](middleware.md)：

```rust
if auth.check().await? {
    // The user is logged in...
}

if let Some(user_id) = auth.id().await? {
    // ...
}
```

当您的`&Request`没有提取器时，例如在Inertia中间件的[`share`](inertia.md#shared-data)方法中，请使用显式类型注释调用`request.user()`：

```rust
async fn share(&self, request: &Request) -> laravel::Result<Props> {
    let user: Option<User> = request.user().await?;

    Ok(props! { user => user })
}
```

如果只需要检查是否有人登录而不加载模型，则调用`request.authenticated()`，它返回`bool`，不需要类型参数：

```rust
if request.authenticated().await? {
    // ...
}
```

Laravel 在请求期间缓存已解析的用户，因此`Auth`、`Authenticated`、`request.user()`和`request.authenticated()`都共享相同的查找。

<a name="protecting-routes"></a>
## 保护路由

`Authenticate`中间件只允许登录用户通过。将其附加到路由文件中的一组路由：

```rust
use laravel::auth::Authenticate;
use laravel::prelude::*;

pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.get("/dashboard", dashboard::show);
        route.get("/settings", settings::show);
    });
}
```

<a name="redirecting-guests"></a>
### 重定向未登录用户

`Authenticate`发送一位客人到[登录页面](#marking-pages)。如果访客访问带有`GET`的页面，会话会存储该 URL，以便`Redirect::intended`可以在登录后将其重定向回来。需要 JSON 的请求或没有登录页面的应用程序会收到`401`。

<a name="pages-for-guests-only"></a>
### 仅供访客使用的页面

`RedirectIfAuthenticated`中间件将登录用户发送至[主页](#marking-pages)，否则发送至`/`。将其用于只有访客需要的页面，例如登录页面：

```rust
use laravel::auth::RedirectIfAuthenticated;

route.middleware(RedirectIfAuthenticated).group(|route| {
    route.get("/login", auth::show_login);
    route.post("/login", auth::login);
});
```

<a name="logging-out"></a>
## 注销

如需注销用户，请调用`logout`。它清除会话，重新生成会话 ID 和CSRF令牌，并使用户在所有设备上的“记住我”cookie 无效：

```rust
use laravel::auth::Auth;
use laravel::inertia::Inertia;
use laravel::prelude::*;

pub async fn logout(auth: Auth<User>, inertia: Inertia) -> laravel::Result<Redirect> {
    auth.logout().await?;

    inertia.clear_history();

    Ok(Redirect::to("/"))
}
```

注销后，浏览器的后退按钮仍然可以显示用户登录时看到的页面。使用[Inertia](inertia.md#history-encryption)，在Inertia中间件中打开历史记录加密，并在用户注销时调用`clear_history`，如上所述。然后后退按钮无法恢复这些页面：

```rust
impl inertia::Middleware for HandleInertiaRequests {
    // ...

    fn configure(&self, config: inertia::Config) -> inertia::Config {
        config.encrypt_history(true)
    }
}
```

<a name="logging-out-the-current-device"></a>
### 退出当前设备

如需仅让用户退出当前设备，请拨打`logout_current_device`。与`logout`一样，它清除会话，重新生成会话 ID 和 CSRF 令牌，并删除该浏览器的“记住我”cookie，但用户其他设备上的“记住我”cookie 继续工作：

```rust
auth.logout_current_device().await?;
```

<a name="logging-out-other-devices"></a>
### 注销其他设备

如果用户忘记在共享计算机上注销，他们可以从他们正在使用的设备上注销其他会话。询问他们当前的密码并将其传递给`logout_other_devices`：

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct LogoutOtherDevices {
    #[validate(required)]
    password: Password,
}

pub async fn logout_other_devices(
    auth: Auth<User>,
    Valid(form): Valid<LogoutOtherDevices>,
) -> laravel::Result<Redirect> {
    auth.logout_other_devices(&form.password).await?;

    Ok(Redirect::back().with("status", "You're logged out on your other devices."))
}
```

如果密码不正确，Laravel 在`password`上返回验证错误。否则，Laravel 会使用户的其他会话和“记住我”cookie 失效。这并不撤销[个人访问令牌](api-authentication.md)。

<a name="password-confirmation"></a>
## 密码确认

在构建应用时，你可能会执行敏感操作，要求用户在继续之前确认其密码，例如查看恢复码、更新计费设置或删除其账户。为了保护这些路由，请将`RequirePassword`附加到`src/routes/web.rs`中，并将确认表单本身保留在该组之外：

```rust
use laravel::auth::{Authenticate, RequirePassword};
use laravel::http::middleware::Throttle;

route.middleware(Authenticate).group(|route| {
    route.get("/confirm-password", password::show);

    route
        .post("/confirm-password", password::confirm)
        .middleware(Throttle::per_minute(5));
});

route
    .get("/settings/security", security::show)
    .middleware(RequirePassword::default());
```

`RequirePassword`将访客引导至登录页面。如果登录用户在过去三个小时内未确认其密码，Laravel 会将其重定向到标记为`#[laravel::auth::page(confirm_password)]`的处理函数。期望 JSON 的请求会收到`423`响应。

在`src/http/handlers/password.rs`中，显示一个带有`password`字段的表单。当用户提交后，调用`confirm_password`并将其重定向到他们最初请求的页面：

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::http::handlers::dashboard;
use crate::models::User;

#[laravel::auth::page(confirm_password)]
pub async fn show() -> Page {
    inertia::render("Auth/ConfirmPassword", props! {})
}

#[laravel::input]
#[validate(authenticated)]
pub struct ConfirmPassword {
    #[validate(required)]
    password: Password,
}

pub async fn confirm(
    auth: Auth<User>,
    form: Valid<ConfirmPassword>,
) -> laravel::Result<Redirect> {
    auth.confirm_password(&form.password).await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

如果密码不正确，Laravel 对`password`返回验证错误；否则，它会记住会话中的确认。如需比默认三小时更频繁地要求确认，请传递一个持续时间，例如`RequirePassword::within(15.minutes())`。

如果用户填写表单时确认过期，则当浏览器包含你网站上的`Referer`时，`Redirect::intended`会将其发送回表单，或者退回到你提供的路由。Laravel 不会重放原始表单提交，因此用户需要再次提交表单。

测试中，将`password_confirmed`链接到`acting_as`即可访问受保护的路由，无需先提交确认表：

```rust
app.get("/settings/security")
    .acting_as(&user)
    .password_confirmed()
    .await
    .assert_ok();
```

<a name="changing-a-password"></a>
## 更改密码

如需更改已登录用户的密码，请调用`update_password`。它对密码进行哈希处理，存储哈希值，并使当前设备保持登录状态。还要求提供当前密码，因此发现用户笔记本电脑未锁定的人无法接管该帐户：

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct UpdatePassword {
    #[validate(required, current_password)]
    current_password: Password,
    #[validate(required, password, confirmed)]
    password: Password,
}

pub async fn update(
    auth: Auth<User>,
    Valid(form): Valid<UpdatePassword>,
) -> laravel::Result<Redirect> {
    auth.update_password(&form.password).await?;

    Ok(Redirect::back().with("status", "Password updated."))
}
```

更改密码会使用户退出所有其他会话和“记住我”cookie，包括攻击者正在使用的任何 cookie。每当存储的哈希发生更改时，即使你以其他方式存储它（例如，通过控制台命令），也会发生这种情况。

<a name="request-guards"></a>
## 无状态认证

对于大多数移动应用和集成，你只需要[个人访问令牌](api-authentication.md)即可。如果你的应用已经颁发了自己的凭据，你可以在[服务](container.md)上实施`RequestGuard`。它的`user`方法检查传入的`Request`并返回匹配的用户，如果请求无法通过身份认证则返回`None`。

存储每个 API 令牌的哈希值而不是纯文本令牌，这样数据库泄漏就不会暴露实时凭证。假设您的`users`表有一个`api_token`列，其中包含用[`sha2`](https://docs.rs/sha2)和[`hex`](https://docs.rs/hex)包计算的 SHA-256 哈希值，并使用`cargo add sha2 hex`安装。该守卫在`src/http/guards.rs`中从`Authorization: Bearer`标头读取不记名令牌：

```rust
use laravel::auth::RequestGuard;
use laravel::container::singleton;
use laravel::prelude::*;
use sha2::{Digest, Sha256};

use crate::models::User;

#[singleton]
pub struct ApiTokens;

impl RequestGuard for ApiTokens {
    type User = User;

    async fn user(&self, request: &mut Request) -> laravel::Result<Option<User>> {
        let Some(token) = request.bearer_token() else {
            return Ok(None);
        };

        let hash = hex::encode(Sha256::digest(token));

        User::first_where(User::api_token.eq(hash)).await
    }
}
```

要使用守卫保护路由，请使用`Authenticate::via`，它会为每个请求运行守卫：

```rust
use laravel::auth::Authenticate;

route.middleware(Authenticate::via::<ApiTokens>()).group(|route| {
    route.get("/me", users::me);
});
```

如果守卫返回`Ok(None)`，则 Laravel 尝试任何备用认证守卫。默认情况下，访客会收到 JSON 请求的`401`响应或浏览器请求的重定向到登录页面。要发送不记名二次验证，请返回`Err(laravel::abort(401).with_header("WWW-Authenticate", "Bearer"))`。即使路由允许访客或有其他认证守卫，错误也会导致身份认证停止。

如果你的守卫验证其他凭证数据，例如 API 密钥记录或令牌声明，你可以在返回`Ok(Some(user))`之前将其附加到带有`request.extensions_mut().insert(...)`的请求，以便处理函数和后续中间件可以读取它。仅在对用户进行身份认证后附加数据，因为备用认证守卫可能会对其他人进行身份认证。

一旦认证守卫验证了请求，`Authenticated<User>`、`Auth<User>`和`request.user()`就会解析为该用户：

```rust
use laravel::prelude::*;

pub async fn me(Authenticated(user): Authenticated<User>) -> Json<User> {
    Json(user)
}
```

请求守卫无需会话即可工作。当自定义守卫验证无状态请求时，`login`、`attempt`、`logout`、`logout_current_device`和`update_password`返回服务器错误。Laravel 的内置[个人访问令牌](api-authentication.md)还允许用户无需会话即可更改密码。

<a name="fallback-guards"></a>
### 备用认证守卫

要在同一路由上接受多个守卫请求，请连锁`.or::<G>()`。Laravel 按顺序尝试守卫并使用找到的第一个用户：

```rust
route
    .get("/items", items::index)
    .middleware(Authenticate::via::<ApiTokens>().or::<DeviceTokens>());
```

要在没有请求守卫匹配时退回到会话守卫，请链接`.or_session()`。由于会话回退会读取会话，因此请在具有会话的路由上使用它，例如`web`组中的路由或具有`EncryptCookies`和`StartSession`组的`api`路由。请注意，在`web`路由上，`PreventRequestForgery`在路由中间件之前运行，因此来自非浏览器令牌客户端的状态更改（`POST`、`PUT`、`PATCH`、`DELETE`）请求需要 CSRF 处理或单独的无状态`api`路由：

```rust
route
    .get("/me", users::me)
    .middleware(Authenticate::via::<ApiTokens>().or_session());
```

<a name="optional-authentication"></a>
### 可选认证

为了允许客人通过公共路由，在存在凭证时定制其响应，链`.optional()`。在无状态路由上，`Option<Authenticated<User>>`为客人提取`None`，`Auth<User>::user()`返回`Ok(None)`，而不是因为缺少会话而失败。如果没有`.or_session()`，`.optional()`即使在`web`路由上也会忽略会话 cookie；链`.or_session().optional()`（无论顺序）尝试请求守卫，然后是会话守卫，并且仍然允许客人：

```rust
// Bearer token or guest (stateless API route)...
route
    .get("/posts", posts::index)
    .middleware(Authenticate::via::<ApiTokens>().optional());

// Bearer token, browser session, or guest (web route)...
route
    .get("/feed", feed::index)
    .middleware(Authenticate::via::<ApiTokens>().or_session().optional());
```

<a name="events"></a>
## 事件

你可能想要记录用户登录的时间或在他们重置密码时通知他们。Laravel 在`laravel::auth::events`中提供以下[事件](events.md)。对于携带用户的事件，请将`U`替换为你的用户类型，例如`LoggedIn<User>`：

| 活动 | 发送时间 |
| --- | --- |
| `AttemptingLogin` | `attempt`即将检查凭据。|
| `CredentialsValidated<U>` | 在用户登录之前，`attempt`或`validate`发现凭据有效。|
| `CurrentDeviceLoggedOut<U>` | `logout_current_device`注销用户，或者会话停止登录其用户，因为他们在其他地方更改了密码。|
| `EmailVerified<U>` | `EmailVerification::verify`验证之前未验证的地址。|
| `LoggedIn<U>` | `login`或`attempt`让用户登录，或者“记住我”cookie 让他们重新登录。|
| `LoggedOut<U>` | `logout`注销用户。|
| `LoginFailed<U>` | `attempt`失败，因为凭据错误。|
| `LoginThrottled` | 密码检查超出登录限制。|
| `OtherDevicesLoggedOut<U>` | `logout_other_devices`或`update_password`用户在其他设备上注销。|
| `PasswordReset<U>` | `Passwords::reset`使用有效令牌重置密码。|
| `PasswordResetLinkSent<U>` | Laravel 将重置邮件排队或你的自定义发件人成功。|
| `PasswordUpdated<U>` | `update_password`修改密码。|
| `RecoveryCodesGenerated<U>` | Laravel 在设置或更换设置时生成恢复码。|
| `RecoveryCodeUsed<U>` | 恢复码完成登录。`remaining`告诉你还剩多少个密码。|
| `Registered<U>` | 你的注册处理函数在创建账户后调度此事件。|
| `TwoFactorChallenged<U>` | 登录需要第二个因素。|
| `TwoFactorDisabled<U>` | 用户删除其身份验证器。|
| `TwoFactorEnabled<U>` | 用户确认双因素设置。|
| `TwoFactorFailed<U>` | Laravel 登录时拒绝无效或已使用的代码。|
| `TwoFactorThrottled<U>` | 用户在登录或设置期间超出了代码尝试限制。|
| `UserAuthenticated<U>` | 请求从会话或个人访问令牌加载其用户，或者`login`或`attempt`登录用户。|

例如，如果你在`users`表和`User`模型中添加了`last_login_at`列，则可以在`src/listeners/`中定义[监听器](events.md#defining-listeners)，以便在用户每次登录时更新它：

```rust
use laravel::auth::events::LoggedIn;
use laravel::event::{Event, listener};
use laravel::model::update;

use crate::models::User;

#[listener]
pub async fn record_last_login(event: Event<LoggedIn<User>>) -> laravel::Result<()> {
    let mut user = event.user.clone();

    update!(user { last_login_at: laravel::now() }).await?;

    Ok(())
}
```

<a name="dispatching-the-registered-event"></a>
### 派发 `Registered` 事件

你的应用决定用户何时注册。在你的[注册处理函数](#logging-in-a-user-you-already-have)中，在创建用户之后、调用`login`之前调度`Registered`。与身份认证期间分派的事件 Laravel 不同，来自你[派遣自己](events.md)事件的监听器的错误将返回到你的处理函数：

```rust
use laravel::auth::events::Registered;

laravel::event::dispatch(Registered { user: user.clone() }).await?;
```

<a name="event-payloads-and-listener-behavior"></a>
### 事件数据与监听器行为

对于登录和安全审核监听器，多个事件与用户一起携带附加字段：

- `LoggedIn`包括`event.remember`，当用户在登录时选中“记住我”以及当记住 cookie 将其重新登录时，即为`true`。要区分这些情况，请在请求中选中[`via_remember`](#remembering-users)。当用户启用[双因素认证](two-factor-authentication.md)时，密码匹配后会触发`CredentialsValidated`，因此请等待`LoggedIn`后再记录完成的登录。
- `AttemptingLogin`、`LoginFailed`和`LoginThrottled`包括`event.login`（提交的邮箱地址或用户名，而不是密码）。`LoginFailed`还包括`event.user`（如果没有找到匹配的用户，则为`None`），并且受限制的尝试会用`event.ip`和`event.retry_after`而不是`AttemptingLogin`和`LoginFailed`触发`LoginThrottled`。
- `TwoFactorThrottled`包括`event.user`和`event.retry_after`，它告诉你用户必须等待多长时间才能重试。Laravel 在阻止尝试时不检查代码或调度`TwoFactorFailed`。

Laravel[报告](errors.md#reporting-errors)即使监听器运行[事务提交后](events.md#database-transactions)，监听器错误也不会中断身份认证，并且如果事务回滚，则丢弃挂起的事件。在测试中使用[请求守卫](#request-guards)或`acting_as`验证用户不会调度登录事件。

<a name="testing"></a>
## 测试

要以登录用户身份发送测试请求，请使用`acting_as`：

```rust
use app::models::User;
use laravel::testing::prelude::*;

#[laravel::test]
async fn the_dashboard_greets_the_user(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get("/dashboard")
        .acting_as(&user)
        .await
        .assert_ok()
        .assert_see(&format!("Hello, {}", user.name));

    Ok(())
}
```

`acting_as`也适用于[请求认证守卫](#request-guards)保护的路由，无需运行守卫。

要测试日志记录本身，请创建一个带有工厂的用户并将其凭据发布到您的登录路径：

```rust
use app::models::User;
use laravel::model::create;
use laravel::testing::prelude::*;

#[laravel::test]
async fn users_can_log_in(app: Application) -> laravel::Result<()> {
    let user = create!(User::factory() { password: "password" }).await?;

    let response = app
        .post("/login")
        .form([("email", user.email.as_str()), ("password", "password")])
        .await;

    response
        .assert_redirect_to("/dashboard")
        .assert_authenticated_as(&user);

    app.get("/dashboard")
        .with_cookies_from(&response)
        .await
        .assert_ok();

    Ok(())
}
```

`assert_authenticated`验证用户是否登录到会话，`assert_authenticated_as(&user)`验证哪个用户登录，`assert_guest`确认没有用户经过身份认证（例如，在提交无效密码后）。传递`with_cookies_from(&response)`将响应的会话 cookie 带入下一个请求。

要测试受[`RequirePassword`](#password-confirmation)保护的路由而不先提交确认表，请将`password_confirmed`链接到`acting_as`：

```rust
#[laravel::test]
async fn users_can_view_security_settings(
    app: Application,
) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get("/settings/security")
        .acting_as(&user)
        .password_confirmed()
        .await
        .assert_ok();

    Ok(())
}
```
