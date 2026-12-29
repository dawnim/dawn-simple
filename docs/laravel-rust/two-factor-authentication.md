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

```rust
tx.schema()
    .alter("users", |table| {
        table.text("two_factor").nullable();
    })
    .await
```

接下来，在`src/models/user.rs`中的`User`模型中添加相应的字段。`Authenticatable`派生通过名称识别`two_factor`字段。此[加密列](encryption.md)存储用户的验证器密钥和未使用的恢复码，并保持`None`直到用户确认设置：

```rust
use laravel::auth::{Authenticatable, RememberToken, TwoFactorCredentials};
use laravel::crypt::Encrypted;
use laravel::hash::PasswordHash;
use laravel::model::model;

#[model]
#[derive(Authenticatable)]
pub struct User {
    pub id: u64,
    pub name: String,
    pub email: String,
    #[serde(skip)]
    pub password: PasswordHash,
    #[serde(skip)]
    pub remember_token: Option<RememberToken>,
    #[serde(skip)]
    pub two_factor: Option<Encrypted<TwoFactorCredentials>>,
    // ...
}
```

如需检查用户是否启用了双重认证，请拨打`user.has_two_factor()`。该方法返回`false`直到用户确认设置。

<a name="challenging-users-at-login"></a>
## 登录时进行二次验证

你的[登录处理函数](authentication.md#attempting-a-login)保持不变。当用户启用双因素认证时，`attempt`会将他们重定向到你的二次验证页面。用户在输入有效代码之前仍保持访客身份。

直接调用 `login` 会让用户立即登录。若需手动登录用户（例如在[密码重置处理函数](passwords.md#logging-in-after-a-reset)中），请使用 `auth.login(&user).with_two_factor().await?`，确保启用了双因素认证的用户仍需输入验证码。

在`src/routes/web.rs`中将二次验证路由添加到你的登录路由旁边：

```rust
use laravel::auth::RedirectIfAuthenticated;

route.middleware(RedirectIfAuthenticated).group(|route| {
    route.get("/two-factor-challenge", two_factor::show_challenge);
    route.post("/two-factor-challenge", two_factor::challenge);
});
```

用`#[laravel::auth::page(two_factor_challenge)]`标记显示二次验证表单的处理函数，以便 Laravel 在用户提交密码后将用户重定向到那里。在`src/http/handlers/two_factor.rs`中，接受`TwoFactor<User>`作为处理函数参数，并将提交的代码传递给`challenge`：

```rust
use laravel::auth::TwoFactor;
use laravel::hash::Password;
use laravel::inertia::{self, props};
use laravel::prelude::*;

use crate::http::handlers::{auth, dashboard};
use crate::models::User;

#[laravel::auth::page(two_factor_challenge)]
pub async fn show_challenge(
    two_factor: TwoFactor<User>,
) -> laravel::Result<Response> {
    if two_factor.challenged_user().await?.is_none() {
        return Ok(redirect!(auth::show_login).into_response());
    }

    Ok(inertia::render("Auth/TwoFactorChallenge", props! {}).into_response())
}

#[laravel::input]
#[validate(anyone)]
pub struct Challenge {
    #[validate(required)]
    code: Password,
}

pub async fn challenge(
    two_factor: TwoFactor<User>,
    form: Valid<Challenge>,
) -> laravel::Result<Redirect> {
    two_factor.challenge(&form.code).await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

在二次验证表单上使用文本输入，以便用户可以输入带前导零的代码或粘贴恢复码，并将`code`声明为[`Password`](hashing.md#password-fields)以使其远离日志和旧输入。每个代码只能使用一次。当代码有效时，Laravel 让用户登录并接受登录表单中的“记住我”选项。

请在 `code` 字段旁显示验证错误。Laravel 将每个账户的尝试次数限制为每分钟五次，即使重新发起登录也不会重置限制。待完成的二次验证会在十分钟后过期，此时 `challenged_user` 返回 `None`。登录页应显示会话中的 `status` 消息，说明为何需要重新登录。

当登录请求需要 JSON 时，Laravel 响应`{"two_factor": true}`而不是重定向。然后，客户端应使用同一会话将代码提交到你的二次验证路由。无效代码返回`422`响应，过多尝试返回`429`，而你的二次验证处理函数选择成功响应（例如，返回 JSON 而不是上面显示的重定向）。

<a name="managing-two-factor-authentication"></a>
## 管理双因素认证

要让用户启​​用、确认或禁用二步验证并查看其恢复码，请在`src/routes/web.rs`中注册你的安全设置路由。由于这些路由管理敏感的账户设置，因此你可以使用`RequirePassword`中间件通过[密码确认](authentication.md#password-confirmation)来保护它们：

```rust
use laravel::auth::RequirePassword;

route.middleware(RequirePassword::default()).group(|route| {
    route.get("/settings/two-factor", two_factor::show);
    route.post("/settings/two-factor", two_factor::enable);
    route.post("/settings/two-factor/confirm", two_factor::confirm);

    route.post(
        "/settings/two-factor/recovery-codes",
        two_factor::regenerate_recovery_codes,
    );

    route.delete("/settings/two-factor", two_factor::disable);
});
```

下面的部分将逐步介绍每个处理函数的实现。

<a name="displaying-the-qr-code"></a>
### 显示二维码

用户选择启用双因素认证时，调用 `enable` 开始设置。Laravel 会将未完成的设置保存在会话中，因此刷新页面仍会显示同一个二维码。在 `src/http/handlers/two_factor.rs` 中，将二维码和手动设置所需的密钥传给页面：

```rust
use laravel::auth::TwoFactor;
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;
use serde_json::json;

use crate::models::User;

pub async fn enable(two_factor: TwoFactor<User>) -> laravel::Result<Redirect> {
    two_factor.enable().await?;

    Ok(Redirect::back())
}

pub async fn show(
    user: Authenticated<User>,
    two_factor: TwoFactor<User>,
) -> laravel::Result<Page> {
    let setup = match two_factor.pending()? {
        Some(setup) => Some(json!({
            "qrCode": setup.qr_code_svg()?,
            "key": setup.secret(),
        })),
        None => None,
    };

    let recovery_codes = user
        .two_factor
        .as_ref()
        .map(|credentials| credentials.recovery_codes());

    Ok(inertia::render("Settings/TwoFactor", props! {
        setup => setup,
        recoveryCodes => recovery_codes,
    }))
}
```

当存在`setup`时，显示 SVG 并要求用户使用其身份验证器应用扫描它，或者如果无法扫描它，则手动输入设置密钥。`recoveryCodes`的`null`值表示用户尚未启用双因素认证，而空列表表示他们已使用所有恢复码。

使用 Inertia，启用[历史加密](inertia.md#history-encryption)并清除注销历史记录，以使这些值远离浏览器的后退按钮。

<a name="confirming-setup"></a>
### 确认设置

在登录时要求输入代码之前，请确保用户可以生成代码。要求他们输入应用中的第一个代码并将其传递给`confirm`：

```rust
use laravel::auth::TwoFactor;
use laravel::hash::Password;
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct ConfirmTwoFactor {
    #[validate(required)]
    code: Password,
}

pub async fn confirm(
    two_factor: TwoFactor<User>,
    form: Valid<ConfirmTwoFactor>,
) -> laravel::Result<Redirect> {
    two_factor.confirm(&form.code).await?;

    Ok(Redirect::back())
}
```

验证码匹配后，Laravel 会启用双因素认证并生成八个恢复码。`confirm` 会将用户重定向回设置页，此时可在 `user.two_factor` 上通过 `recovery_codes()` 获取恢复码：

```rust
if let Some(credentials) = &user.two_factor {
    let codes = credentials.recovery_codes();
    // ...
}
```

通常只在用户刚刚确认设置后，或明确选择查看或重新生成恢复码时，才在界面中显示恢复码。请提醒用户将恢复码存放在无需手机也能访问的安全位置。

<a name="regenerating-recovery-codes"></a>
### 重新生成恢复码

如果用户丢失密码或使用了最后一个密码，请拨打`regenerate_recovery_codes`。新代码立即替换所有以前的代码：

```rust
use laravel::auth::TwoFactor;
use laravel::prelude::*;

pub async fn regenerate_recovery_codes(
    two_factor: TwoFactor<User>,
) -> laravel::Result<Redirect> {
    two_factor.regenerate_recovery_codes().await?;

    Ok(Redirect::back())
}
```

<a name="disabling-two-factor-authentication"></a>
### 停用双因素认证

要取消尚未完成的设置或停用双因素认证，请调用 `disable`。如果用户已确认启用，Laravel 会删除验证器密钥和剩余的恢复码，并注销该用户在其他浏览器中的会话：

```rust
use laravel::auth::TwoFactor;
use laravel::prelude::*;

pub async fn disable(two_factor: TwoFactor<User>) -> laravel::Result<Redirect> {
    two_factor.disable().await?;

    Ok(Redirect::back())
}
```

要配对新手机，用户必须首先禁用双因素认证。已开机状态下拨打`enable`不会生成新的二维码。当用户[再次启用它](#displaying-the-qr-code)时，要求他们用新手机扫描二维码，然后[确认设置](#confirming-setup)。在他们这样做之前，仅凭密码就足以登录。

<a name="testing"></a>
## 测试

要在不扫描二维码的情况下测试设置，请在开始设置的响应上调用`two_factor_code`。它返回用户的身份验证器应用现在显示的六位代码。发送带有代码的响应 cookie，以便 Laravel 可以在同一会话中找到待处理的设置：

```rust
use app::models::User;
use laravel::testing::prelude::*;

#[laravel::test]
async fn users_can_enable_two_factor(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    let setup = app
        .post("/settings/two-factor")
        .acting_as(&user)
        .password_confirmed()
        .await;

    app.post("/settings/two-factor/confirm")
        .acting_as(&user)
        .with_cookies_from(&setup)
        .form([("code", setup.two_factor_code())])
        .await
        .assert_redirect()
        .assert_valid(&["code"]);

    assert!(User::find_or_fail(user.id).await?.has_two_factor());

    Ok(())
}
```

如果你正在测试登录，则可以完全跳过设置。创建`TwoFactorCredentials::generate()`用户并提交`current_code`返回的代码：

```rust
use app::models::User;
use laravel::auth::TwoFactorCredentials;
use laravel::model::create;
use laravel::testing::prelude::*;

#[laravel::test]
async fn a_login_requires_both_factors(app: Application) -> laravel::Result<()> {
    let credentials = TwoFactorCredentials::generate()?;

    let user = create!(User::factory() {
        password: "password",
        two_factor: &credentials,
    })
    .await?;

    let response = app
        .post("/login")
        .form([("email", user.email.as_str()), ("password", "password")])
        .await;

    response
        .assert_redirect_to("/two-factor-challenge")
        .assert_guest();

    app.post("/two-factor-challenge")
        .with_cookies_from(&response)
        .form([("code", credentials.current_code())])
        .await
        .assert_authenticated_as(&user);

    Ok(())
}
```
