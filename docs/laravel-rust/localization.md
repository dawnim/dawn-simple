# 本地化

- [简介](#introduction)
- [配置](#configuration)
- [编写译文](#writing-translations)
- [翻译文本](#translating-text)
    - [替换占位符](#replacing-placeholders)
    - [复数形式](#plurals)
    - [在模板中翻译](#translating-in-templates)
- [选择请求语言](#choosing-the-language-of-a-request)
- [翻译 Laravel 内置消息](#translating-laravels-messages)
- [验证消息](#validation-messages)
    - [翻译字段名称](#translating-field-labels)
- [队列任务和邮件](#queued-jobs-and-emails)
    - [使用收件人的语言](#recipient-languages)
    - [邮件主题](#mail-subjects)
- [扩展包翻译](#package-translations)

<a name="introduction"></a>
## 简介

> [!NOTE]
> 新建的 Laravel 应用默认不含 `lang` 目录。要添加语言或翻译 Laravel 的内置消息，可以手动创建该目录，也可以运行 `laravel lang:publish` 命令。

Laravel 的本地化功能可以按语言读取文本，让页面、验证错误、通知和邮件都支持多种语言。

译文保存在应用的 `lang` 目录中，每种语言对应一个 JSON 文件：

```text
lang/
    es.json
    fr.json
```

每个文件都将应用显示的英文原文映射到相应译文。例如，`lang/es.json` 中保存西班牙语译文：

```json
{
    "Dashboard": "Tablero",
    "Welcome back, :name!": "¡Bienvenido de nuevo, :name!"
}
```

然后调用 `lang::get!` 获取译文。由于英文原文本身就是键，找不到译文时仍会显示英文原文：

```rust
use laravel::lang;

let title = lang::get!("Dashboard");
```

<a name="configuration"></a>
## 配置

应用的默认语言是 `en`。在 `.env` 文件中可以修改默认语言，并设置找不到译文时使用的回退语言：

```ini
APP_LOCALE=en
APP_FALLBACK_LOCALE=en
```

<a name="writing-translations"></a>
## 编写译文

按语言代码命名文件，例如西班牙语用 `es.json`，法语用 `fr.json`，巴西葡萄牙语用 `pt_BR.json`。键必须与英文原文完全一致，包括占位符和标点，值为对应的译文：

```json
{
    "Dashboard": "Tablero",
    "Your order has shipped.": "Tu pedido ha sido enviado."
}
```

如果当前语言缺少某条译文或译文为空，Laravel 会先尝试去掉区域代码后的语言，例如 `pt_BR` 会查找 `pt.json`，再尝试 `APP_FALLBACK_LOCALE` 指定的语言。如果所有文件都没有对应译文，则直接显示英文原文。

Laravel 在应用启动时加载翻译文件，编辑后需重启服务器。如果文件格式无效，应用会启动失败，错误消息会指出具体文件。

你的应用从磁盘读取这些文件，因为它们没有编译到其二进制文件中。当你部署到自己的服务器时，请将`lang`目录放在二进制文件旁边。如果该目录丢失，你的应用仍会启动，但会以英文显示你的文本。要了解更多信息，请查看部署指南的[服务器上发生了什么](deployment.md#what-goes-on-the-server)部分。

<a name="translating-text"></a>
## 翻译文本

将英文文本传递给`lang::get!`即可获取当前语言版本。保存配置文件后，这里理函数会闪烁翻译后的状态消息：

```rust
use laravel::lang;
use laravel::prelude::*;

pub async fn update(session: Session) -> Redirect {
    // Save the profile...

    session.flash("status", lang::get!("Your profile has been saved."));

    Redirect::to("/profile")
}
```

<a name="replacing-placeholders"></a>
### 替换占位符

你可以在翻译字符串中定义占位符，方法是在它们前面加上`:`前缀，例如`:name`。当使用`lang::get!`检索翻译时，将每个占位符的值作为命名参数传递：

```rust
let greeting = lang::get!("Welcome back, :name!", name = user.name);
```

用大写字母书写的占位符，例如`:Name`，将值的第一个字母大写，而全大写占位符，例如`:NAME`，将整个值大写：

```rust
// "Welcome, Taylor!"
let greeting = lang::get!("Welcome, :Name!", name = "taylor");

// "Welcome, TAYLOR!"
let shout = lang::get!("Welcome, :NAME!", name = "taylor");
```

翻译可能会在目标语言需要的地方重新排序占位符：

```json
{
    ":count items in :folder": "En :folder hay :count elementos"
}
```

<a name="plurals"></a>
### 复数形式

不同的语言对于基于计数的字符串复数有不同的规则。要翻译依赖于数字的消息，请将计数以及英语单数和复数形式传递给`lang::choice!`。Laravel 自动将`:count`占位符替换为你提供的数字：

```rust
// "1 comment" or "5 comments"...
let comments = lang::choice!(count, ":count comment", ":count comments");
```

你可以在复数文本后传递额外的命名占位符，如`lang::get!`：

```rust
let summary = lang::choice!(
    count,
    ":name left :count comment",
    ":name left :count comments",
    name = user.name,
);
```

在你的语言的 JSON 文件中，定义一个由英语复数字符串键入的条目，其值是一个包含该语言所需的每个复数形式的对象。例如，捷克语翻译文件 (`lang/cs.json`) 可能会为零、一、二到四 (`few`) 以及五或更多 (`other`) 定义单独的形式：

```json
{
    ":count comments": {
        "=0": "Žádné komentáře",
        "one": ":count komentář",
        "few": ":count komentáře",
        "other": ":count komentářů"
    }
}
```

[Unicode 复数类别](https://www.unicode.org/cldr/charts/latest/supplemental/language_plural_rules.html)之后可用的按键：`zero`、`one`、`two`、`few`、`many`、`other`。你只需要包含目标语言使用的类别，例如西班牙语的`one`和`other`，但你应该始终包含`other`作为默认后备。

如果你需要特殊的措辞来表示确切的数字，请添加一个键，例如`=0`。当你在`lang/en.json`中定义英语字符串时，这也适用于它们：

```json
{
    ":count comments": {
        "=0": "No comments yet",
        "one": ":count comment",
        "other": ":count comments"
    }
}
```

<a name="translating-in-templates"></a>
### 在模板中翻译

在[模板](templates.md)内，你可以使用`__`函数检索翻译后的字符串，并将任何占位符值作为命名参数传递：

```html
<h1>{{ __("Welcome back, :name!", name=user.name) }}</h1>
```

要在模板内处理[多元化](#plurals)，请使用`trans_choice`函数：

```html
<p>{{ trans_choice(count, ":count comment", ":count comments") }}</p>
```

与模板中的其他值一样，翻译后的文本会被转义，因此用户名无法将 HTML 添加到页面。

<a name="choosing-the-language-of-a-request"></a>
## 选择请求语言

每个传入请求都从你配置的`APP_LOCALE`开始。要以不同的语言为访客提供服务，请在处理函数运行之前调用`lang::set_locale`。你设置的语言区域仅适用于当前请求，因此并发请求永远不会相互干扰。

一种常见的方法是使用`request.preferred_locale()`从浏览器的`Accept-Language`消息头协商语言。此方法将消息头与`APP_LOCALE`和`lang`目录中的翻译文件进行匹配，因此请求`es-MX`的浏览器会自动匹配`lang/es.json`。你可以通过在`src/http/middleware/localize.rs`中创建中间件将其应用到每个请求：

```rust
use laravel::http::{Next, Request, Response, middleware};
use laravel::lang;

#[middleware]
pub async fn localize(request: Request, next: Next) -> Response {
    lang::set_locale(request.preferred_locale());

    next.run(request).await
}
```

然后将其附加到`src/app.rs`中的全局中间件中，以便它在每个请求上运行：

```rust
.with_middleware(|middleware, _| {
    middleware.append(localize);
})
```

如果你的用户在其设置中选择了一种语言，请改为设置该语言，例如从`users`表的`locale`列中设置。要读取当前语言，例如页面`<html>`标签的`lang`属性，请调用`lang::locale()`：

```rust
let locale = lang::locale();
```

<a name="translating-laravels-messages"></a>
## 翻译 Laravel 内置消息

Laravel 包括针对验证错误、登录失败、分页链接和密码重置邮件等功能的内置消息。要将这些字符串发布到语言文件中进行翻译，请使用语言代码运行`lang:publish`命令：

```shell
laravel lang:publish es
```

该命令将每条消息添加到`lang/es.json`并带有一个空翻译供你填写，如果你没有翻译则创建该文件。在你翻译消息之前，它会以你的后备语言或英语显示。

升级 Laravel 后再次运行该命令以添加任何新消息。它按字母顺序对文件进行排序，并且不会更改你编写的翻译。

<a name="validation-messages"></a>
## 验证消息

[验证](validation.md)错误消息通过与应用的其余部分相同的 JSON 文件进行转换。无需手动查找和输入每个内置消息模板，而是运行`laravel lang:publish <locale>`来填充语言文件中的每个内置验证模板，然后填写翻译：

```json
{
    "The :attribute field is required.": "El campo :attribute es obligatorio.",
    "The :attribute field must be accepted.": "El campo :attribute debe ser aceptado."
}
```

你用英语用`.message(...)`编写的任何自定义消息或在自定义规则中用`field.reject(...)`编写的任何自定义消息也会由其英文文本翻译，因此你在英语中定义的[自定义消息和标签](validation.md#custom-messages-and-labels)适用于每种语言：

```rust
#[laravel::input]
pub struct StoreUser {
    #[validate(
        required.message("Please enter your :attribute."),
        email,
        label = "email address",
    )]
    email: String,
}
```

```json
{
    "Please enter your :attribute.": "Por favor, ingresa tu :attribute.",
    "email address": "correo electrónico"
}
```

<a name="translating-field-labels"></a>
### 翻译字段名称

当验证规则失败时，Laravel 会将错误消息中的`:attribute`占位符替换为字段的显示名称。默认情况下，该名称源自字段的单词标识符，例如`last_name`字段的`"last name"`，或者你使用`label = "..."`分配的任何自定义标签（例如`"email address"`）。

如果没有翻译字段名称，西班牙语验证错误仍将包含英语属性名称（例如`"El campo email address es obligatorio."`）。要也翻译字段名称，请将每个英文标签添加为 JSON 文件中自己的键：

```json
{
    "The :attribute field is required.": "El campo :attribute es obligatorio.",
    "email address": "correo electrónico",
    "last name": "apellido"
}
```

Laravel 在填写`:attribute`之前分别翻译消息模板和字段标签，因此缺少的邮件字段现在显示为`"El campo correo electrónico es obligatorio."`。

<a name="queued-jobs-and-emails"></a>
## 队列任务和邮件

邮件和通知被翻译成发送它们的请求的语言，并且任务以分派时的当前语言运行。这包括 Laravel 发送的邮件，例如[密码重置](passwords.md)和[邮件验证](verification.md)链接。

<a name="recipient-languages"></a>
### 使用收件人的语言

Laravel 允许你在请求当前语言区域之外的语言区域中发送邮件，[通知](notifications.md)允许你在请求当前语言区域之外的语言区域中发送邮件，并在消息排队时保留该语言区域。在评估可邮寄或通知时发送时链接`locale`方法以切换到所需语言，然后在完成后恢复到请求的语言区域：

```rust
use laravel::{mail, notification};

mail::to(&user)
    .locale("es")
    .queue(OrderShipped { order_id: order.id })
    .await?;

notification::to(&user)
    .locale("es")
    .queue(InvoicePaid { invoice })
    .await?;
```

由于 Laravel 仅在构建消息时切换到收件人的语言区域，因此请在可邮寄的模板、其`build`方法或通知的通道方法（例如`to_mail`和`to_sms`）内翻译文本，而不是在将其排队的处理函数中翻译：

```rust
use laravel::lang;
use laravel::mail::{Mailable, Message};

impl Mailable for OrderShipped {
    fn build(&self) -> laravel::Result<Message> {
        Ok(Message::new()
            .subject(lang::get!("Order #:id has shipped", id = self.order_id))
            .text(lang::get!("Your order is on the way.")))
    }
}
```

<a name="user-preferred-locales"></a>
#### 用户偏好的语言区域

有时，应用会将每个用户的首选语言区域存储在其账户中。将用户转换为邮件`Address`时附加该语言区域，以便 Laravel 在你向该用户发送邮件时自动使用它：

```rust
use laravel::mail::Address;

impl From<&User> for Address {
    fn from(user: &User) -> Self {
        Address::new(&user.email)
            .with_name(&user.name)
            .with_locale(&user.locale)
    }
}
```

一旦用户的`Address`上设置了`with_locale`，则不再需要在每次发送时调用`locale`：

```rust
mail::to(&user)
    .queue(OrderShipped { order_id: order.id })
    .await?;
```

通知使用邮件通道的`mail_address`返回的`Address`中的语言区域。对于短信等其他渠道，在渠道的收件人特征上实现`preferred_locale`：

```rust
use laravel::notification::ReceivesSms;
use laravel::sms::PhoneNumber;

impl ReceivesSms for User {
    fn sms_number(&self) -> Option<PhoneNumber> {
        self.phone.as_deref().map(PhoneNumber::new)
    }

    fn preferred_locale(&self) -> Option<String> {
        Some(self.locale.clone())
    }
}
```

当你通知多个收件人时，每个人都会以自己的首选语言收到通知。当向多个收件人发送一封邮件时，仅当每个收件人共享相同的语言区域时，Laravel 才会使用他们的首选语言。

<a name="mail-subjects"></a>
### 邮件主题

可邮寄的`#[mail(subject = "...")]`属性中定义的主题会自动翻译。完全按照写入方式将主题字符串添加到 JSON 文件中，包括任何带大括号的占位符：

```json
{
    "Order #{order_id} has shipped": "El pedido #{order_id} ha sido enviado"
}
```

可邮寄也可以[在方法中构建其主题](mail.md#writing-mailables)，它以邮件的语言运行，因此你可以在那里调用`lang::get!`和`lang::choice!`。

<a name="package-translations"></a>
## 扩展包翻译

[扩展包](packages.md)可以发送自己的翻译文件。将包的 JSON 文件放在其`lang`目录中，并使用`laravel::embed!`将它们注册到其服务提供者中，以便将它们捆绑到编译后的二进制文件中：

```rust
use laravel::container::Registrar;
use laravel::foundation::ServiceProvider;

pub struct InspireServiceProvider;

impl ServiceProvider for InspireServiceProvider {
    fn register(&self, app: &mut Registrar) {
        app.translations(laravel::embed!("lang"));
    }
}
```

当你的应用自己的文件翻译相同的文本时，你的翻译获胜，因此你可以更改包的措辞而无需编辑包。
