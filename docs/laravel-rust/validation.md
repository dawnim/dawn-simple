# 数据验证

- [简介](#introduction)
- [验证快速入门](#validation-quickstart)
    - [定义输入](#typed-input)
    - [处理请求](#handling-the-request)
    - [可选字段](#optional-fields)
    - [请求可能省略的字段](#fields-a-request-may-leave-out)
    - [枚举和 ID 字段](#enum-and-id-fields)
    - [转换输入字段](#transforming-input-fields)
    - [在某个领域的第一次失败时停止](#bail)
    - [验证响应](#validation-responses)
- [显示错误和旧输入](#errors-and-old-input)
    - [具有多种表单的页面](#pages-with-several-forms)
- [请求中的授权和规则](#request-hooks)
    - [授权请求](#authorizing-the-request)
    - [从请求中添加规则](#adding-rules-from-the-request)
- [使用 Precognition 实时验证](#precognition)
- [在处理函数中验证](#validating-in-a-handler)
    - [验证后添加错误](#adding-errors-after-validation)
- [在请求之外验证](#validating-outside-a-request)
- [忽略错误值的过滤器](#lenient-input)
- [可用规则](#rules)
    - [文本和选择](#text-and-choices)
    - [数字](#numeric-bounds)
    - [日期和时间](#calendar-dates)
    - [格式](#formats)
    - [存在和接受](#presence-and-acceptance)
    - [数据库记录](#database-records)
    - [密码](#passwords)
    - [当前密码](#current-password)
    - [文件](#files)
- [条件规则](#conditional-rules)
- [嵌套对象](#nested-objects)
- [验证列表](#validating-lists)
    - [包含与去重校验](#contains-and-distinct)
- [自定义消息和标签](#custom-messages-and-labels)
- [自定义规则](#custom-rules)
    - [异步检查](#async-rules)
- [测试](#testing)

<a name="introduction"></a>
## 简介

数据验证用于在使用输入之前检查其内容。例如，注册表单必须包含电子邮件地址，API 也不应允许客户端排序`-3`件商品。在 Laravel 中，用Rust结构体描述预期输入，并为字段声明规则。全部规则通过后，处理函数才会收到该结构体。否则，浏览器用户会被重定向回表单并看到需要修改的字段，API 客户端则收到列出错误的 JSON 响应。

Laravel 包含文本、数字、日期、电子邮件地址、文件和数据库记录等格式的规则，您可以编写自己的规则。要了解各个部分如何组合在一起，让我们看一下验证表单的完整示例。

<a name="validation-quickstart"></a>
## 验证快速入门

例如，假设您的应用程序允许用户撰写博客文章。在`src/routes/web.rs`中，一条路由显示新帖子的表单，另一条路由在用户提交表单后存储该帖子：

```rust
use laravel::prelude::*;

use crate::http::handlers::posts;

pub fn routes(route: &mut Router) {
    route.get("/posts/create", posts::create);
    route.post("/posts", posts::store);
}
```

<a name="typed-input"></a>
### 定义输入

接下来，在保存帖子处理函数的模块中，将表单的输入描述为结构体。用`#[laravel::input(fills = Post)]`标记该结构体，它会为其派生出`Deserialize`和`Validate`，并让您将其保存到`Post`中。然后将每个字段的规则放在`#[validate(...)]`属性中：

```rust
use laravel::prelude::*;

use crate::models::Post;

#[laravel::input(fills = Post)]
#[validate(anyone)]
pub struct StorePost {
    #[validate(required, max_length(255), unique(Post::title))]
    title: String,
    #[validate(required)]
    body: String,
}
```

Laravel 按照您编写的顺序检查每个字段的规则。要了解有关您可能使用的规则的更多信息，请查看[可用规则](#rules)。

`#[validate(anyone)]`表示任何能到达该路由的人都可以提交表单。您根据请求验证的每种类型都必须说明谁可以提交该请求。因此，验证没有`anyone`、`authenticated`或[`authorize`功能](#authorizing-the-request)的类型的处理函数无法编译。为了将焦点集中在规则上，本页后面的规则示例省略了此属性，但您自己的类型需要它。

`String`字段仅接受文本，而数字字段（例如`u32`）仅接受适合它的数字，因此您不需要类型规则。

<a name="handling-the-request"></a>
### 处理请求

现在在你的`store`处理函数中接受一个`Valid<T>`参数。它必须是处理函数的最后一个参数，因为它读取请求的正文：

```rust
use laravel::model::create;
use laravel::prelude::*;

use crate::models::Post;

pub async fn store(Valid(form): Valid<StorePost>) -> laravel::Result<Redirect> {
    let post = create!(Post { ..form }).await?;

    Ok(redirect!(show, post.id))
}
```

您的`store`处理函数仅在输入适合结构并通过每个规则时运行。如果没有，Laravel 会将用户发送回带有错误的表单，并且您的处理函数永远不会运行。

<a name="saving-the-input-to-a-model"></a>
`fills = Post`使`StorePost`成为`Post`模型的填充结构。它的每个字段填充同名的`Post`列，`create!`末尾的`..form`将字段复制到新帖子中。填充结构还列出了请求可以写入的唯一列。 Laravel 会忽略结构未声明的任何提交字段，因此用户无法将`is_admin=1`添加到表单中并更改您从未向他们显示的列。要了解更多信息，请查看模型指南的[填充结构](models.md#fill-structs)部分。

<a name="reading-the-request-with-the-input"></a>
`Valid<T>`和`Request`都读取请求的正文，因此处理函数不能同时读取两者。如果您的处理函数也需要该请求，请将`ValidRequest<T>`作为其最后一个参数。它像`Valid<T>`一样验证`T`，并且其`into_parts`方法返回输入和请求。例如，如果您的`posts`表有一个用于审核垃圾邮件的`ip_address`列，则该处理函数会记录每个帖子的来源地址：

```rust
use laravel::validation::ValidRequest;

pub async fn store(input: ValidRequest<StorePost>) -> laravel::Result<Redirect> {
    let (form, request) = input.into_parts();

    let post = create!(Post { ip_address: request.ip().to_string(), ..form }).await?;

    Ok(redirect!(show, post.id))
}
```

如果只需要读取输入，则不需要`into_parts`。你可以直接在`ValidRequest`（`input.title`）上读取输入的字段，其`request`方法返回请求。

<a name="optional-fields"></a>
### 可选字段

如果用户可以将字段留空（例如发布帖子的日期），则将该字段声明为`Option`。Laravel 的默认`TrimStrings`和`ConvertEmptyStringsToNull`[中间件](middleware.md)在验证运行之前将空文本输入转换为`null`，`Option`字段将`null`接收为`None`。如果用户确实填写了该字段，该字段的其他规则仍会检查该值：

```rust
#[laravel::input]
pub struct StorePost {
    #[validate(required, max_length(255))]
    title: String,
    #[validate(date)]
    publish_on: Option<laravel::time::civil::Date>,
}
```

像`max_length`和`date`这样的普通规则会跳过缺失的字段和空白字符串。它们仅在可为空的字段上跳过`null`（例如，`Option`）。当空值应该失败时添加`required`。

<a name="fields-a-request-may-leave-out"></a>
### 请求可能省略的字段

`Option`字段无法区分请求遗漏的字段和发送为空的字段。 HTML 表单会发送每个字段，因此通常没问题。 JSON`PATCH`请求，或仅发送更改内容的Inertia表单，会忽略用户未触及的字段。在那里，缺失字段通常意味着“保留当前值”，而`null`意味着“清除它”。

将这些字段声明为`Sometimes<T>`。请求遗漏的字段是`Sometimes::Missing`，验证会跳过其所有规则，包括`required`。请求发送的字段为`Sometimes::Present`，其规则照常运行：

```rust
use laravel::validation::Sometimes;

#[laravel::input]
#[validate(authenticated)]
pub struct EditProfile {
    #[validate(required, max_length(255))]
    pub name: Sometimes<String>,
    #[validate(max_length(1000))]
    pub bio: Sometimes<Option<String>>,
}
```

| 请求 | `name` | `bio` |
| --- | --- | --- |
| 省略两个字段 | `Missing` | `Missing` |
| 将`name`发送为`"Taylor"` | `Present("Taylor")` | `Missing` |
| 将`bio`发送为`null`或空白 | `Missing` | `Present(None)` |
| 将`name`发送为`null`或空白 | 失败：“名称字段是必需的。” | `Missing` |

因此，`Sometimes`字段上的`required`表示“如果已发送，则不为空”。请求发送的`Sometimes<String>`字段必须包含文本，即使没有`required`。要让已发送字段为空，请将其声明为`Sometimes<Option<String>>`，如`bio`一样。

在处理函数中，匹配字段或使用其助手。 `present()`以`Option`的形式返回发送的值，`is_missing()`表示请求是否将该字段遗漏，`is_null()`表示`Sometimes<Option<T>>`字段是否发送为空。当您将[填充结构](#saving-the-input-to-a-model)保存到模型时，Laravel 会跳过每个`Missing`字段，因此这些列会保留其当前值。要了解更多信息，请查看模型指南的[仅更新请求发送的字段](models.md#updating-only-the-fields-a-request-sends)部分。

<a name="enum-and-id-fields"></a>
### 枚举和 ID 字段

新帖子可能是草稿或立即发布，但只有现有帖子可以存档。为字段类型导出`Enum`，就像导出[枚举列](models.md#enum-columns)一样。然后将你在创建帖子时允许的变体传递给`one_of`：

```rust
use laravel::prelude::*;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Serialize, Deserialize, Enum)]
#[serde(rename_all = "snake_case")]
pub enum Visibility {
    Draft,
    Published,
    Archived,
}

#[laravel::input]
pub struct StorePost {
    #[validate(required, max_length(255))]
    title: String,
    #[validate(one_of([Visibility::Draft, Visibility::Published]))]
    visibility: Visibility,
}
```

Laravel 通过 Serde 名称比较变体，因此`visibility=published`解码为`Visibility::Published`，而`visibility=archived`验证失败。你还可以将变体传递给`not_one_of`、`contains`、`doesnt_contain`和[条件规则](#conditional-rules)。

某些应用程序将 ID 包装在自己的类型中，因此无法将`CategoryId`传递到`UserId`所属的位置。为这样的包装器派生`Newtype`，该字段接受并验证与其包装的类型相同的输入：

```rust
#[derive(Clone, Copy, Debug, Deserialize, Newtype)]
pub struct CategoryId(i64);

#[laravel::input]
pub struct StorePost {
    #[validate(required, max_length(255))]
    title: String,
    #[validate(min_value(1))]
    category_id: CategoryId,
}
```

<a name="transforming-input-fields"></a>
### 转换输入字段

有时，你需要在验证或存储字段之前规范化字段的大小写：小写邮箱地址，以便数据库唯一索引匹配，无论用户如何键入它们，或者大写国家/地区和优惠券代码。你可以将`#[transform(lowercase)]`或`#[transform(uppercase)]`添加到输入或查询结构上的任何字符串字段：

```rust
use laravel::prelude::*;

use crate::models::User;

#[laravel::input(fills = User)]
#[validate(anyone)]
pub struct RegisterUser {
    #[validate(required, max_length(255))]
    name: String,
    #[transform(lowercase)]
    #[validate(required, email, unique(User::email))]
    email: String,
    #[transform(uppercase)]
    #[validate(required, min_length(2), max_length(2))]
    country: String,
}
```

一旦请求绑定到结构中，Laravel 就会在验证规则、动态`rules`钩子之前运行`#[transform(..)]`，并且您的处理函数会看到该值。如果用户提交`Taylor@Example.com`，则`unique`规则会在数据库中查询`taylor@example.com`，并且您的处理函数会收到`taylor@example.com`。当浏览器表单验证失败时，旧输入会保留用户最初键入的内容。

`#[transform(..)]`适用于`String`字段，`Newtype`适用于`String`周围的包装器，以及保存字符串的`Option`、`Sometimes`、`Box`、`Vec`、集合和映射字段。它适用于`Valid<T>`、`ValidRequest<T>`、`request.parse()`、`request.json()`和`Query<T>`。要在每个请求中转换字段，无论哪个结构绑定它，请改用带有[`transform_input`](requests.md#transforming-input)的中间件。

<a name="bail"></a>
### 在某个领域的第一次失败时停止

有时，你会希望在第一次失败后停止检查字段，例如跳过对已经太长的标题的数据库查询。为此，请将`bail`添加到字段规则中。在此示例中，如果标题长度超过 255 个字符，则`unique`规则从不查询数据库：

```rust
#[validate(bail, required, max_length(255), unique(Post::title))]
title: String,
```

`bail`只停止自己的场。其他字段不断验证，因此用户仍然可以看到每个需要修复的字段。当[存在规则](#presence-and-acceptance)（例如`required`）失败时，即使没有`bail`，Laravel 也会跳过该字段的其余规则。

<a name="validation-responses"></a>
### 验证响应

当验证失败时，Laravel 根据请求类型进行响应：

- `web`组中的路由上的浏览器表单会重定向回上一页。错误和提交的输入会进入会话，因此表单可以[给他们看](#errors-and-old-input)。
- [Inertia](inertia.md#validation-errors)表单获得相同的重定向，并且页面在其`errors`属性中收到错误。
- 需要 JSON 的请求或`api`组中的路由会得到`422 Unprocessable Content`，错误为 JSON。
- 浏览器请求没有会话的路由无法通过重定向携带错误，因此会得到`422`错误页面。

JSON 响应有一个包含第一个错误和其余错误计数的`message`，以及一个包含每个字段消息的`errors`对象。嵌套字段在其键中使用点：

```json
{
    "message": "The title field is required. (and 1 more error)",
    "errors": {
        "title": ["The title field is required."],
        "author.name": ["The author.name field is required."]
    }
}
```

<a name="errors-and-old-input"></a>
## 显示错误和旧输入

当 Web 路由上的验证失败时，Laravel 会将用户重定向回并显示验证错误，以便您的页面可以将它们显示在每个字段旁边或表单上方的摘要中。

#### Inertia

如果您的应用程序使用[Inertia](inertia.md#validation-errors)，Laravel 会自动填充页面的`errors`属性，同时保持用户输入完整。 Inertia 的`<Form>`组件通过其 render prop 公开`errors`，因此您可以显示单个字段的消息或循环遍历表单上的每个错误：

```tsx
import { Form } from "@inertiajs/react";

export default function CreatePost() {
    return (
        <Form action="/posts" method="post">
            {({ errors }) => (
                <>
                    {Object.keys(errors).length > 0 && (
                        <ul className="errors">
                            {Object.entries(errors).map(([field, message]) => (
                                <li key={field}>{message}</li>
                            ))}
                        </ul>
                    )}

                    <label htmlFor="title">Title</label>
                    <input id="title" name="title" />
                    {errors.title && <p className="error">{errors.title}</p>}
                </>
            )}
        </Form>
    );
}
```

#### MiniJinja

当使用 MiniJinja 渲染服务器端模板时，Laravel 会闪烁错误并将提交的输入发送到会话以进行下一个请求。使用`error`读取字段的第一个错误，使用`old`用用户输入的内容重新填充字段，并传递默认值作为初始渲染的第二个参数：

```html
<!-- resources/views/posts/create.html -->

<label for="title">Title</label>
<input id="title" name="title" value="{{ old('title', '') }}">

{% if error('title') %}
    <p class="error">{{ error('title') }}</p>
{% endif %}
```

您的视图还会收到`errors`映射中的每个错误，按字段键入，因此`errors.title`包含标题的所有消息。要列出表单上方的每条消息，请循环遍历映射：

```html
{% if errors %}
    <ul class="errors">
        {% for field, messages in errors|items %}
            {% for message in messages %}
                <li>{{ message }}</li>
            {% endfor %}
        {% endfor %}
    </ul>
{% endif %}
```

要查看显示错误的完整表单，请查看模板指南的[验证错误和旧输入](templates.md#validation-errors-and-old-input)部分。

如果你需要在处理函数中使用旧输入，[`request.old::<String>("title")`](requests.md#old-input)将返回提交的值作为你指定的类型。它接受点路径 (`author.name`)，并在字段未提交或不是该类型时返回`None`。

旧输入从不包含密码或上传的文件，因此用户再次输入这些内容。 Laravel 省略了已验证类型的每个[`Password`](hashing.md#password-fields)字段，以及任何名为`password`、`password_confirmation`或`current_password`的字段。要将其他字段排除在会话之外，请用[`dont_flash`](errors.md#keeping-input-out-of-old-input)列出它们。

<a name="pages-with-several-forms"></a>
### 具有多种表单的页面

当页面有两个具有相同字段的表单时，例如登录表单和注册表单都具有`email`字段，请根据其输入类型命名每个表单，以将其错误分开：

```rust
use laravel::hash::Password;

#[laravel::input]
#[validate(anyone, form = "login")]
pub struct Login {
    #[validate(required, email)]
    email: String,
    #[validate(required)]
    password: Password,
}
```

#### Inertia

Inertia 页在其名称下收到命名表单的错误（例如，`errors.login.email`）。将`errorBag`传递给`<Form>`，使其`errors`渲染属性自动限定为该形式：

```tsx
import { Form } from "@inertiajs/react";

export default function LoginForm() {
    return (
        <Form action="/login" method="post" errorBag="login">
            {({ errors }) => (
                <>
                    {Object.keys(errors).length > 0 && (
                        <ul className="errors">
                            {Object.entries(errors).map(([field, message]) => (
                                <li key={field}>{message}</li>
                            ))}
                        </ul>
                    )}

                    <label htmlFor="email">Email</label>
                    <input id="email" name="email" type="email" />
                    {errors.email && <p className="error">{errors.email}</p>}
                </>
            )}
        </Form>
    );
}
```

#### MiniJinja

在MiniJinja模板中，将表单名称传递给`error`以读取该表单的消息。 `errors`图仅包含没有名称的表单错误：

```html
{% if error("email", form="login") %}
    <p class="error">{{ error("email", form="login") }}</p>
{% endif %}
```

每个命名表单的错误也都在`form_errors`中，由表单名称键入。使用`form_errors.login`列出`login`表单的所有错误，或使用`form_errors.login.email`列出某一字段的消息：

```html
{% if form_errors.login %}
    <ul class="errors">
        {% for field, messages in form_errors.login|items %}
            {% for message in messages %}
                <li>{{ message }}</li>
            {% endfor %}
        {% endfor %}
    </ul>
{% endif %}
```

#### 范围处理函数错误

你的处理函数在验证后返回的错误（包括来自[`invalid!`](#adding-errors-after-validation)的错误）将自动限定为同一命名表单。例如，由于这里理函数接受`Valid<Login>`，因此当`auth.attempt`拒绝无效凭据时，错误将出现在 Inertia 页的`errors.login.email`和 MiniJinja 模板中的`error("email", form="login")`下：

```rust
use laravel::auth::Auth;
use laravel::prelude::*;

pub async fn login(
    auth: Auth<User>,
    Valid(form): Valid<Login>,
) -> laravel::Result<Redirect> {
    auth.attempt(&form.email, &form.password).await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

当页面上的多个表单提交相同的输入类型时（例如每个评论下的回复表单），请使用隐藏的`_form`字段来命名每个表单：`<input type="hidden" name="_form" value="reply-7">`。如果请求发送的类型的`_form`字段也有名称，则 Laravel 使用`_form`字段的名称。

<a name="request-hooks"></a>
## 请求中的授权和规则

有时，形式需要的不仅仅是规则。例如，重命名团队的表单应检查用户是否可以重命名它，并且规则可能取决于谁在请求。为了将该逻辑保持在表单规则旁边，而不是在每个采用表单的处理函数中，请在输入类型上实现`ValidatesRequest`。

`ValidatesRequest`有两个作用。 `authorize`决定谁可以提交类型，`rules`添加取决于请求的规则。 `Valid<T>`在你的处理者之前运行。假设每个`User`都有一个`is_admin`旗帜和一个`is_premium`计划。只有管理员可以重命名他们的团队，高级团队的名称更长：

```rust
use laravel::prelude::*;
use laravel::validation::{Rule, Rules, ValidatesRequest};

#[laravel::input]
pub struct UpdateTeam {
    #[validate(required, max_length(255))]
    name: String,
}

impl ValidatesRequest for UpdateTeam {
    async fn authorize(request: &Request) -> laravel::Result<bool> {
        let admin = request
            .user::<User>()
            .await?
            .is_some_and(|user| user.is_admin);

        Ok(admin)
    }

    async fn rules(&self, request: &Request, rules: Rules) -> laravel::Result<Rules> {
        let premium = request
            .user::<User>()
            .await?
            .is_some_and(|user| user.is_premium);

        Ok(rules.field("name", [Rule::max_length(if premium { 255 } else { 50 })]))
    }
}

pub async fn update(Valid(team): Valid<UpdateTeam>) -> laravel::Result<Redirect> {
    // Only admins get here, with a name that fits their plan...

    Ok(Redirect::back())
}
```

`authorize`为必填项，`rules`为选填项。如果省略`rules`，Laravel 将使用结构体字段中声明的规则进行验证。当你写`rules`时，它的`rules`参数已经保存了结构体上声明的规则。调用`rules.field("name", ..)`会向`name`字段添加更多规则，而不是替换它已有的规则。所以在这个例子中，团队的名字仍然必须从结构体中传递`required`和`max_length(255)`，然后是用户计划的限制。

只有您的处理函数验证的结构才需要`ValidatesRequest`。 [嵌套结构](#nested-objects)或[列表项](#validating-lists)总是使用在其自己的字段中声明的规则。例如，如果团队表单也采用团队的帐单地址，则只有`UpdateTeam`实现`ValidatesRequest`。 Laravel 用`Address`字段的规则检查`billing_address`：

```rust
#[laravel::input]
pub struct UpdateTeam {
    #[validate(required, max_length(255))]
    name: String,
    billing_address: Address,
}

#[laravel::input]
pub struct Address {
    #[validate(required, max_length(255))]
    street: String,
    #[validate(required)]
    city: String,
}
```

<a name="authorizing-the-request"></a>
### 授权请求

`authorize`在验证之前运行。如果返回`false`，则请求失败并显示`403`并显示消息“此操作未经授权。”，并且 Laravel 不会验证输入。

要告诉用户您拒绝请求的原因，请使用您自己的消息中止而不是返回`false`：

```rust
async fn authorize(request: &Request) -> laravel::Result<bool> {
    let admin = request
        .user::<User>()
        .await?
        .is_some_and(|user| user.is_admin);

    if !admin {
        laravel::abort!(403, "Only team admins can rename a team.");
    }

    Ok(true)
}
```

对于两个最常见的答案，您可以跳过写`authorize`：

- `#[validate(anyone)]`允许任何人提交表单（例如，联系人或登录表单）。
- `#[validate(authenticated)]`允许任何登录用户提交（如更改密码表单）。访客获得与[`Authenticate`](authentication.md#redirecting-guests)中间件相同的响应：重定向到登录页面，或`401`用于需要 JSON 的请求。

```rust
#[laravel::input]
#[validate(authenticated)]
pub struct UpdateProfile {
    #[validate(required, max_length(255))]
    name: String,
}
```

如果你编写自己的`authorize`方法并返回`false`，则访客将获得`403`而不是重定向到你的登录页面。要让访客登录，请将[`Authenticate`](authentication.md#protecting-routes)中间件附加到表单的路由中。

<a name="authorizing-with-a-policy"></a>
#### 通过策略授权

当[策略](authorization.md)决定谁可以提交表单时，命名策略方法而不是写`authorize`。对于该方法采用的每条记录，传递`route("...")`以及命名该记录的路由参数：

```rust
use crate::policies::PostPolicy;

#[laravel::input]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    title: String,
}
```

在像`PUT /posts/{post}`这样的路由上，Laravel 找到帖子并检查`PostPolicy::update`是否为当前用户。拒绝会得到策略的响应，通常是带有消息的`403`。

当参数名称与蛇形大小写的模型名称匹配时，你可以省略参数名称。由于`PostPolicy::update`期望`Post`，Laravel 寻找`{post}`：

```rust
#[validate(authorize(PostPolicy::update, route))]
```

对于没有记录的方法，省略参数（`authorize(PostPolicy::create)`）。要了解如何传递多个记录，请查看授权指南的[授权表格](authorization.md#authorizing-a-form)部分。

<a name="adding-rules-from-the-request"></a>
### 从请求中添加规则

有时，规则需要 URL 命名的记录。例如，假设客户在`POST /products/{product}/orders`订购产品。订单要求的数量不应超过产品的库存。

要在 Laravel 授权请求后添加规则，请在`authenticated`、`anyone`或`authorize(...)`旁边使用`rules = Self::rules`。Laravel 将请求和你在字段中声明的规则传递给你的方法。在这里，`request.model("product")`找到产品，以便你可以将数量限制为当前库存：

```rust
use laravel::prelude::*;
use laravel::validation::{Rule, Rules};

use crate::models::Product;

#[laravel::input]
#[validate(authenticated, rules = Self::rules)]
pub struct StoreOrder {
    #[validate(required, min_value(1))]
    quantity: u32,
}

impl StoreOrder {
    async fn rules(&self, request: &Request, rules: Rules) -> laravel::Result<Rules> {
        let product: Product = request.model("product").await?;

        Ok(rules.field("quantity", [Rule::max_value(product.stock)]))
    }
}
```

如果 URL 中没有包含该 ID 的产品，则请求将获得`404`。 Laravel 每个请求都会查找一次产品，因此您的处理函数也可以采用`product: Product`参数，而无需其他查询。

你也可以在此拨打[`request.bound()`](routing.md#records-in-route-parameters)。Laravel 采用蛇形命名的模型名字，因此要求`Product`告诉 Laravel 寻找`{product}`：

```rust
let product: Product = request.bound().await?;
```

因为 Laravel 在调用`rules`之前将输入解码到结构体中，所以在选择要添加的规则时，您还可以检查`self`上的字段。例如，Webhook 表单可能需要 HTTP Webhook 的 HTTPS URL 和队列 Webhook 的标识符：

```rust
use laravel::prelude::*;
use laravel::validation::{Rule, Rules};

#[laravel::input]
#[validate(authenticated, rules = Self::rules)]
pub struct StoreWebhook {
    #[validate(required, one_of(["http", "queue"]))]
    kind: String,
    #[validate(required)]
    target: String,
}

impl StoreWebhook {
    async fn rules(&self, _request: &Request, rules: Rules) -> laravel::Result<Rules> {
        if self.kind == "http" {
            Ok(rules.field("target", [Rule::url(["https"])]))
        } else {
            Ok(rules.field("target", [Rule::alpha_dash()]))
        }
    }
}
```

<a name="precognition"></a>
## 使用 Precognition 实时验证

如果你的应用使用[Inertia](inertia.md)、Laravel，预识别可让你在用户填写表单时即时验证字段。例如，当有人写帖子时，你可以在写完正文之前让他们知道标题已被占用，根据`StorePost`上的规则进行检查，而不保存帖子。

<a name="enabling-precognition-on-a-route"></a>
#### 在路由上启用 Precognition

在`src/routes/web.rs`中，在处理表单的路由上调用`precognitive`：

```rust
route.post("/posts", posts::store).precognitive();
```

你也可以在[路由组](routing.md#route-groups)上调用`precognitive`来为组中的每路由启用实时验证：

```rust
route.precognitive().group(|route| {
    route.post("/posts", posts::store);
    route.patch("/posts/{post}", posts::update);
});
```

当你的前端发送实时验证请求（由`Precognition: true`消息头标识）时，Laravel 匹配路由并像正常提交一样运行其所有中间件。然后，它解析处理函数的`Valid<T>`输入，运行任何授权检查，并评估正在检查的字段的验证规则。

验证完成后，Laravel 会在调用你的路由处理函数之前停止。如果字段通过，Laravel 响应空`204 No Content`响应；如果失败，它会返回包含错误消息的`422`JSON 响应，以便 Inertia 可以将它们显示在表单输入旁边。由于处理函数本身永远不会执行，因此你的数据库写入和其他副作用保持不变，并且处理函数内的任何手动`request.validate()`调用都不会在实时验证期间运行。

<a name="validating-form-fields"></a>
#### 验证表单字段

Inertia 的[`useForm`](https://laravel.com/inertia/docs/forms)助手内置了对预识别的支持，因此你不需要额外的 JavaScript 包来实时验证字段。将 HTTP 方法和端点 URL 传递给`useForm`，然后在你想要根据后端规则检查该字段时使用字段名称调用`form.validate`。例如，你可以在用户按 Tab 键退出输入后立即验证帖子的标题：

```tsx
import { useForm } from "@inertiajs/react";

export default function PostTitle() {
    const form = useForm("post", "/posts", { title: "", body: "" });

    return (
        <label>
            Title
            <input
                value={form.data.title}
                onChange={event => form.setData("title", event.target.value)}
                onBlur={() => form.validate("title")}
            />
            {form.errors.title && <span>{form.errors.title}</span>}
        </label>
    );
}
```

当`form.validate("title")`运行时，Inertia 将表单的当前值连同`Precognition-Validate-Only: title`标题发送到`/posts`。发送表单数据的其余部分意味着依赖于其他字段的规则（例如密码确认或条件规则）仍然有效，而标题告诉 Laravel 仅报告你询问的字段的错误。

当用户最终提交表单时，Laravel 照常验证每个字段。确保路由使用`POST`、`PUT`或`PATCH`，因为`GET`和`DELETE`请求将其数据放在查询字符串中而不是请求正文中。

请记住，即使用户到目前为止只填写了一个字段，Laravel 仍然会在实时检查期间运行你的[`rules`功能](#adding-rules-from-the-request)。如果你的输入结构中的另一个字段仍然为空或尚未完成输入，则在你的`rules`方法运行时，`self`可能会为其保留默认值，例如`0`用于空整数输入。

<a name="handling-file-uploads"></a>
#### 处理文件上传

Inertia 默认情况下会忽略实时验证请求中的文件输入，因此每次用户在字段之间切换时不会发送大量上传。如果你的表单需要上传的文件（例如帖子的封面图片），请将字段声明为`Option<UploadedFile>`，并且仅在实际提交表单时才需要它，方法是在[`rules`功能](#adding-rules-from-the-request)中检查`request.is_precognitive()`：

```rust
use laravel::http::UploadedFile;
use laravel::prelude::*;
use laravel::validation::{Rule, Rules};

#[laravel::input]
#[validate(authenticated, rules = Self::rules)]
pub struct StorePost {
    #[validate(required, max_length(255))]
    pub title: String,
    #[validate(image, max_kilobytes(2048))]
    pub cover: Option<UploadedFile>,
}

impl StorePost {
    async fn rules(&self, request: &Request, rules: Rules) -> laravel::Result<Rules> {
        if request.is_precognitive() {
            return Ok(rules);
        }

        Ok(rules.field("cover", [Rule::required()]))
    }
}
```

如果你确实想实时验证上传的文件（例如，在用户提交表单之前检查图像的文件类型或大小），请在 Inertia 表单上调用`validateFiles`：

```tsx
const form = useForm("post", "/posts", {
    title: "",
    cover: null as File | null,
});

form.validateFiles();
```

<a name="managing-middleware-side-effects"></a>
#### 管理中间件的副作用

由于预识别会在停止之前运行路由的中间件，因此你应该检查是否有任何中间件执行了实时验证期间不应发生的副作用，例如记录用户活动或增加分析计数器。在路由中间件中，调用`request.is_precognitive()`可以跳过该工作：

```rust
use laravel::http::{Next, Request, Response, middleware};

#[middleware]
pub async fn record_activity(request: Request, next: Next) -> Response {
    if !request.is_precognitive() {
        // Record the user's activity...
    }

    next.run(request).await
}
```

全局中间件在 Laravel 匹配路由之前运行，因此`request.is_precognitive()`还不知道。在全局中间件中，改为调用`request.is_attempting_precognition()`来检查客户端是否发送了`Precognition: true`消息头（尽管消息头本身并不能保证匹配的路由启用预识别）。

<a name="testing-precognition"></a>
#### 测试 Precognition

你可以通过将`.precognitive()`链接到测试请求来在[HTTP 测试](testing.md)中测试实时验证。调用`.precognitive()`会附加`Precognition: true`和`Accept: application/json`消息头，与 Inertia 从浏览器发送的内容相匹配。

要验证单个字段是否通过验证而表单的其余部分仍为空，请包含`Precognition-Validate-Only`消息头并调用`assert_successful_precognition()`。该断言确认 Laravel 响应了`204 No Content`以及`Precognition: true`和`Precognition-Success: true`消息头，这意味着该字段通过了验证并且路由处理函数没有运行：

```rust
app.post("/posts")
    .precognitive()
    .header("Precognition-Validate-Only", "title")
    .json(json!({ "title": "A day in Kyoto", "body": "" }))
    .await
    .assert_successful_precognition();
```

当已检查的字段验证失败时，Laravel 返回仅包含所请求字段的错误的`422`响应，而将未触及字段的错误保留在响应之外：

```rust
app.post("/posts")
    .precognitive()
    .header("Precognition-Validate-Only", "title")
    .json(json!({ "title": "", "body": "" }))
    .await
    .assert_status(422)
    .assert_invalid(&["title"])
    .assert_valid(&["body"]);
```

<a name="validating-in-a-handler"></a>
## 在处理函数中验证

大多数处理函数采取`Valid<T>`。如果您想决定验证失败时会发生什么，请改为选择`Request`并调用`request.validate::<T>()`。如果您在结果上使用`?`，Laravel 会将浏览器重定向回包含错误和用户输入的表单，并向 API 客户端提供列出错误的`422` JSON 响应：

```rust
use laravel::prelude::*;

pub async fn store(request: Request) -> laravel::Result<Redirect> {
    let form: StorePost = request.validate().await?;

    // Store the post...

    Ok(Redirect::back())
}
```

要发送您自己的回复，请匹配`ValidationError`。例如，在不重新加载的情况下交换表单的页面上，此处理函数仅返回表单的模板片段。该片段显示错误并保留用户通过`with_input`输入的内容，并且响应具有`422`状态：

```rust
use laravel::prelude::*;
use laravel::validation::ValidationError;

pub async fn store(request: Request) -> laravel::Result<Response> {
    let form = match request.validate::<StorePost>().await {
        Ok(form) => form,
        Err(ValidationError::Invalid(errors)) => {
            return Ok(view("posts.create", data! {})
                .with_errors(errors)
                .with_input(&request)
                .fragment("form")
                .with_status(StatusCode::UNPROCESSABLE_ENTITY)
                .into_response());
        }
        Err(ValidationError::Failed(error)) => return Err(error),
    };

    // Store the post...

    Ok(redirect!(index).into_response())
}
```

`ValidationError::Invalid`保存字段错误。 `ValidationError::Failed`存在导致验证停止的错误，例如[`unique`规则](#database-records)中的数据库中断。用`?`返回它，以便你的错误处理函数报告它。

<a name="adding-errors-after-validation"></a>
### 验证后添加错误

每条规则只检查一个字段，无法表达应用中的全部业务逻辑。例如，酒店客房是否有空房，既取决于住客选择的入住和退房日期，也取决于数据库中的已有预订。

对于此类检查，请验证规则的功能，然后在处理函数中执行其余操作。如果输入检查不通过，则返回带`invalid!`字段的错误。用户获得与验证失败相同的响应：重定向回包含错误和用户输入的表单，或者 API 客户端的`422` JSON 响应：

```rust
use laravel::prelude::*;
use laravel::time::civil::Date;
use laravel::validation::invalid;

use crate::models::{Booking, Room};

#[laravel::input]
#[validate(authenticated)]
pub struct StoreBooking {
    #[validate(required, exists(Room::id))]
    room_id: i64,
    #[validate(required, label = "arrival date")]
    starts_on: Date,
    #[validate(required, after(starts_on), label = "departure date")]
    ends_on: Date,
}

pub async fn store(Valid(form): Valid<StoreBooking>) -> laravel::Result<Redirect> {
    let taken = Booking::query()
        .filter(Booking::room_id.eq(form.room_id))
        .filter(Booking::starts_on.lt(form.ends_on))
        .filter(Booking::ends_on.gt(form.starts_on))
        .exists()
        .await?;

    if taken {
        invalid!(starts_on => "The room is already booked for some of those dates.");
    }

    // Store the booking...

    Ok(redirect!(bookings::index))
}
```

要将错误添加到带有`invalid!`的嵌套字段，请以“点”表示法写入字段的路径，可以是带引号的文字（`"items.0.quantity"`）或字符串表达式（`format!("items.{index}.quantity")`）。要为字段提供多条消息，请传递一个列表：

```rust
invalid!(
    password => ["The password is too common.", "The password appeared in a data breach."],
    "items.0.quantity" => "Only 3 are left in stock.",
    format!("members.{index}.user_id") => "This user is already a member.",
);
```

如果您想随时收集错误，请构建一个`InvalidInput`并使用字段名称和您发现的每个问题的消息调用`add`。当您从处理函数返回错误时，Laravel 会将用户重定向回包含您添加的每个错误的表单，或者为 API 客户端提供列出错误的`422` JSON 响应。

例如，此处理函数根据其产品的库存检查订单的每个项目：

```rust
use laravel::validation::InvalidInput;

use crate::models::Product;

pub async fn store(Valid(order): Valid<StoreOrder>) -> laravel::Result<Redirect> {
    let mut errors = InvalidInput::new();

    for (index, item) in order.items.iter().enumerate() {
        let product = Product::find_or_fail(item.product_id).await?;

        if i64::from(item.quantity) > product.stock {
            errors.add(
                format!("items.{index}.quantity"),
                format!("Only {} are left in stock.", product.stock),
            );
        }
    }

    if !errors.is_empty() {
        return Err(errors.into());
    }

    // Store the order...

    Ok(redirect!(orders::index))
}
```

要将用户发送回表单以外的其他位置（例如，返回购物车），请自行重定向错误：

```rust
return Ok(redirect!(cart::show).with_errors(errors));
```

在带有[几种形式](#pages-with-several-forms)的页面上，您添加的错误将自动限定为与验证错误相同的表单。 Laravel 使用提交的`_form`名称（如果存在），或者回退到类型的`#[validate(form = "...")]`名称。无论您直接返回错误还是将错误附加到重定向或视图，这都适用。要选择不同的形式，请调用`errors.for_form("register")`。

<a name="validating-outside-a-request"></a>
## 在请求之外验证

有时，您需要检查并非来自请求的数据，例如控制台命令导入的 CSV 文件的每一行。在结构体上派生`Validate`来声明行的规则，构建结构体，然后调用`validate`：

```rust
use laravel::validation::{Validate, ValidationError};

#[derive(Validate)]
struct ImportedPost {
    #[validate(required, max_length(255))]
    title: String,
    #[validate(required)]
    body: String,
}

pub async fn import_row(row: &[String]) -> laravel::Result<()> {
    let post = ImportedPost {
        title: row[0].clone(),
        body: row[1].clone(),
    };

    match post.validate().await {
        Ok(()) => {
            // Store the post...
        }
        Err(ValidationError::Invalid(errors)) => {
            for (field, messages) in errors.errors() {
                for message in messages {
                    println!("{field}: {message}");
                }
            }
        }
        Err(ValidationError::Failed(error)) => return Err(error),
    }

    Ok(())
}
```

`validate`像任何其他`Validate`结构一样检查结构的字段。在返回`laravel::Result`的处理函数中，您可以直接使用`?`传播`post.validate().await?`，Laravel 将`ValidationError::Invalid`转换为 API 请求的`422` JSON 响应，或者重定向回浏览器请求的错误。将`Fill`与`Validate`和`#[fills(Post)]`一起推导，将经过验证的结构直接传递给`create!`或`update!`：

```rust
use laravel::model::{Fill, create};
use laravel::prelude::*;
use laravel::validation::Validate;

use crate::models::{Post, User};

#[derive(Validate, Fill)]
#[fills(Post)]
struct ImportedPost {
    #[validate(required, max_length(255))]
    title: String,
    #[validate(required)]
    body: String,
}

pub async fn import(Authenticated(user): Authenticated<User>) -> laravel::Result<Redirect> {
    let input = ImportedPost {
        title: "Imported post".into(),
        body: "Post contents...".into(),
    };

    input.validate().await?;

    let post = create!(Post { user: &user, ..input }).await?;

    Ok(redirect!(posts::show, &post))
}
```

要了解有关`Fill`结构的更多信息，请查看模型指南的[填充结构](models.md#fill-structs)部分。

<a name="lenient-input"></a>
## 忽略错误值的过滤器

列表页面经常从查询字符串中读取其过滤器，例如`/issues?priority=high&assignee=7`。用户添加书签并共享这些 URL，因此过滤器可能会带有不再有效的值。重定向回来对打开书签的用户没有帮助，因为没有包含可显示错误的表单的上一页。最好删除错误的过滤器并显示列表。

用`#[laravel::query]`标记你的过滤器结构并用`Query<T>`提取它。每个具有后备字段（`Option<T>`、`#[default]`或`#[default = value]`）的字段都是宽松的：如果参数为空，则不会解码（例如，未知的枚举值或`i64`的`assignee=abc`），或者未满足其`#[validate(..)]`规则，Laravel 会删除该字段并使用其后备字段，同时保留其余字段：

```rust
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;
use serde::{Deserialize, Serialize};

#[derive(Deserialize, Serialize, Enum)]
#[serde(rename_all = "snake_case")]
pub enum Priority {
    Low,
    High,
}

#[laravel::query]
#[derive(Serialize)]
pub struct IssueFilters {
    priority: Option<Priority>,
    assignee: Option<i64>,
    #[default]
    #[validate(max_length(100))]
    q: String,
    #[default = 1]
    #[validate(min_value(1))]
    page: u32,
    #[default]
    labels: Vec<i64>,
}

pub async fn index(Query(filters): Query<IssueFilters>) -> Page {
    // Query the issues that match the filters...

    inertia::render("Issues/Index", props! { filters })
}
```

`/issues?priority=bogus&assignee=7&page=0`到达处理者，`priority`为`None`，`assignee`为`Some(7)`，`page`为`1`。没有`Option`或`#[default]`的字段仍为必填字段，如果缺失或无效，请回复`400 Bad Request`。要了解更多信息，请查看[查询字符串输入](requests.md#query-string-input)。

处理函数将过滤器传递回页面，以便页面可以显示应用了哪些过滤器。 Inertia将 props 以 JSON 形式发送到浏览器，因此`IssueFilters`和`Priority`也派生出`Serialize`。

<a name="rules"></a>
## 可用规则

下面的部分列出了 Laravel 包含的每条规则，并按每条规则检查的值类型进行分组。每个部分的表都会显示您在字段的`#[validate(...)]`属性中编写的规则，您通常会将它们放在此处：

```rust
#[laravel::input]
pub struct StorePost {
    #[validate(required, max_length(100))]
    title: String,
    #[validate(required, one_of(["draft", "published"]))]
    status: String,
}
```

当你在代码中添加规则时（例如，在[`rules`功能](#adding-rules-from-the-request)中），每个规则都有一个同名的`Rule`构造函数。接受多个值的规则，例如`one_of`，将它们作为数组：

```rust
rules
    .field("title", [Rule::required(), Rule::max_length(100)])
    .field("status", [Rule::required(), Rule::one_of(["draft", "published"])])
```

大多数规则会跳过缺失字段和空白字符串。在必须有值的字段中添加`required`。

<a name="text-and-choices"></a>
### 文本和选择

| 属性 | 当值为 |
| --- | --- |
| `string` | 文字。 `String`个字段已有此规则 |
| `min_length(3)` | 至少 3 个字符的文本 |
| `max_length(255)` | 最多 255 个字符的文本 |
| `one_of(["draft", "published"])` | 选择之一 |
| `not_one_of(["admin", "root"])` | 没有一个选择 |
| `confirmed` | 与`<name>_confirmation`字段相同（例如`password_confirmation`） |
| `same(email)` | 与其他字段相同 |
| `different(username)` | 与其他领域不同 |
| `alpha` | 仅限字母，任何语言（如`José`） |
| `alpha_num` | 任何语言的字母和数字 |
| `alpha_dash` | 任何语言的字母、数字、破折号和下划线 |
| `ascii` | 仅限 ASCII 字符。添加到`alpha_dash`作为用户名，例如`jane_doe` |
| `lowercase` | 已经是小写了 |
| `uppercase` | 已经是大写了 |
| `starts_with("+1", "+44")` | 以前缀之一开头 |
| `ends_with(".jpg", ".png")` | 以后缀之一结尾 |
| `doesnt_start_with("_")` | 不以任何前缀开头 |
| `doesnt_end_with(".exe")` | 不以任何后缀结尾 |
| `digits(4)` | 正好 4 位数字 |
| `digits_between(4, 6)` | 4 到 6 位数字之间 |
| `min_digits(4)` | 至少 4 位数字 |
| `max_digits(6)` | 最多 6 位数字 |

长度计算字符而不是字节，并且限制包括在内。

<a name="numeric-bounds"></a>
### 数字

| 属性 | 当值为 |
| --- | --- |
| `min_value(1)` | 至少 1 |
| `max_value(100)` | 最多 100 个 |
| `between(0.0, 5.0)` | 从 0 到 5（含） |
| `gt(minimum)` | 比其他领域更伟大 |
| `gte(minimum)` | 大于或等于另一个字段 |
| `lt(price)` | 小于另一个字段 |
| `lte(price)` | 小于或等于另一个字段 |
| `decimal(2)` | 精确到小数点后 2 位的数字 |
| `decimal(2, 4)` | 小数点后 2 到 4 位的数字 |
| `multiple_of(12)` | 12的倍数 |

这些规则比较数字，而不是文本长度，并且它们接受作为文本发送的数字，例如表单的`"12.50"`。例如，此表单接受 1 到 100 件商品的订单，以及 0 到 5 的可选评级：

```rust
#[laravel::input]
pub struct StoreOrder {
    #[validate(required, min_value(1), max_value(100))]
    quantity: u32,
    #[validate(between(0.0, 5.0))]
    rating: Option<f64>,
}
```

<a name="comparing-numeric-fields"></a>
`gt`、`gte`、`lt`和`lte`总是命名另一个字段，而不是字面数字。使用`min_value`、`max_value`或`between`作为固定限制。当缺少其他字段时比较会失败，因此如果客户端必须发送它，请在该字段中添加`required`：

```rust
#[laravel::input]
pub struct PriceRange {
    #[validate(required, min_value(0), label = "minimum price")]
    minimum: u64,
    #[validate(required, gte(minimum), label = "maximum price")]
    maximum: u64,
}
```

<a name="decimal-places-and-multiples"></a>
#### 小数位和倍数

`decimal`统计用户写入的小数位数。 `decimal(2)`、`"12.50"`通过，`"12"`、`"12.5"`、`"12.500"`不通过。如果价格不能为负数，则添加`min_value(0)`：

```rust
use laravel::numeric::Decimal;

#[laravel::input]
pub struct StoreProduct {
    #[validate(required, decimal(2), min_value(0))]
    price: Decimal,
    #[validate(required, multiple_of(12))]
    quantity: u32,
}
```

对于金钱和其他精确金额，请使用`laravel::numeric::Decimal`而不是`f64`。 `Valid<T>`将表单文本和 JSON 数字解码为`Decimal`而不进行四舍五入，并且[数据库](database.md#decimals)准确存储它。 `f64`字段接收一个近似值。

<a name="calendar-dates"></a>
### 日期和时间

| 属性 | 当值为 |
| --- | --- |
| `date` | 真实的日历日期（`2024-02-29`） |
| `datetime` | 带有 UTC 偏移量的时间戳 (`2024-02-29T09:30:00Z`) |
| `date_format("%d/%m/%Y")` | 采用其中一种格式的文本 |
| `timezone` | 时区名称（例如`America/Chicago`） |
| `after(starts_on)` | 在另一个字段的日期或时间之后 |
| `after_or_equal(starts_on)` | 在另一个字段的日期或时间当天或之后 |
| `before(ends_on)` | 在另一个字段的日期或时间之前 |
| `before_or_equal(ends_on)` | 在另一个字段的日期或时间当天或之前 |
| `date_equals(starts_on)` | 与另一个字段的日期或时间相同 |
| `after_today` | 今天之后的日期 |
| `today_or_after` | 今天或稍后的日期 |
| `before_today` | 今天之前的日期 |
| `today_or_before` | 今天或更早的日期 |

HTML`<input type="date">`提交一个日期，例如`2024-02-29`。将字段声明为[`laravel::time::civil::Date`](time.md)，Laravel 会检查该值是否是真实的日历日期，就像`date`规则一样。然后，您的处理函数会收到一个输入的日期：

```rust
use laravel::time::civil::Date;

#[laravel::input]
pub struct StoreBooking {
    #[validate(required, today_or_after, label = "arrival date")]
    starts_on: Date,
    #[validate(required, after_or_equal(starts_on), label = "departure date")]
    ends_on: Date,
}
```

在此示例中，客人可以预订从今天或稍后开始并在开始当天或之后结束的住宿。 Laravel 将日期与其时钟使用的时区 UTC 中的今天日期进行比较，因此对于世界另一个地方的用户来说，今天可能已经是明天了。

`timezone`接受来自 IANA 时区数据库的名称，例如`America/Chicago`或`UTC`。将字段声明为`String`，当您想显示用户所在时区的时间时，将其传递给`in_tz`。例如，`laravel::now().in_tz(&form.timezone)?`返回该区域的当前时间，作为`ZonedDateTime`。要了解更多信息，请查看[时区](time.md#timezones)中的日期和时间指南部分。

<a name="date-times"></a>
#### 日期时间

`datetime`需要带有秒的 RFC 3339 时间戳和 UTC 偏移量（`2024-02-29T09:30:00Z`或`2024-02-29T09:30:00-05:00`）。正如`datetime`规则一样，[`laravel::time::Timestamp`](time.md)字段会自行检查此格式，并且你的处理函数会及时接收该值所描述的时刻。当像`after`这样的规则比较两个时间戳时，它比较的是它们所描述的时刻，而不是所写的时钟时间。例如，`2024-02-29T09:30:00-05:00`在`2024-02-29T10:00:00Z`之后，因为纽约的 9:30 是 UTC 的 14:30：

```rust
use laravel::time::Timestamp;

#[laravel::input]
pub struct StoreAppointment {
    #[validate(required, label = "start time")]
    starts_at: Timestamp,
    #[validate(required, after(starts_at), label = "end time")]
    ends_at: Timestamp,
}
```

> [!NOTE]
> HTML`<input type="datetime-local">`提交的时间没有偏移量，因此它无法传递`datetime`。按`date_format("%Y-%m-%dT%H:%M")`验证，并在处理函数中选择时区。

<a name="date-formats"></a>
#### 日期格式

`date`和`datetime`规则仅接受浏览器日期输入和大多数 API 发送的标准格式（如`2024-02-29`）。有时日期会以另一种格式出现，例如用户在纯文本输入中输入`29/02/2024`的生日。对于这些字段，请使用`date_format`，按照你期望的格式，写成[strf 时间格式](https://docs.rs/jiff/latest/jiff/fmt/strtime/index.html)，如`%d/%m/%Y`。文本必须是完全符合该格式的真实日期，因此`%d/%m/%Y`会拒绝`29/02/2023`和`1/02/2024`。

由于文本不是标准格式，因此将该字段声明为`String`，并在验证后将其解析为日期：

```rust
use laravel::time::civil::Date;
use laravel::validation::Valid;

#[laravel::input]
#[validate(authenticated)]
pub struct UpdateProfile {
    #[validate(required, date_format("%d/%m/%Y"))]
    birthday: String,
}

pub async fn update(Valid(form): Valid<UpdateProfile>) -> laravel::Result<Redirect> {
    let birthday = Date::strptime("%d/%m/%Y", &form.birthday)?;

    // Store the birthday...

    Ok(Redirect::back())
}
```

日期比较规则（`after`、`today_or_after`和其余）在其自己的`date_format`中读取字段，因此你也可以比较以其他格式到达的日期：

```rust
#[laravel::input]
pub struct StoreBooking {
    #[validate(required, date_format("%d/%m/%Y"))]
    starts_on: String,
    #[validate(required, date_format("%d/%m/%Y"), after(starts_on))]
    ends_on: String,
}
```

<a name="formats"></a>
### 格式

| 属性 | 当值为 |
| --- | --- |
| `email` | 电子邮件地址 |
| `url` | `http`或`https`网址 |
| `url("https", "wss")` | 具有其中一种方案的 URL |
| `uuid` | 连字符形式的 UUID |
| `uuid(7)` | 版本 7 的 UUID |
| `ulid` | ULID |
| `ip` | IPv4 或 IPv6 地址 |
| `ipv4` | IPv4 地址 |
| `ipv6` | IPv6 地址 |
| `mac_address` | 一个MAC地址 |
| `hex_color` | 颜色如`#1e90ff` |
| `json` | JSON 文本 |
| `base64` | 填充的 Base64 文本 |
| `regex(r"\A[A-Z]{3}\z")` | 与模式匹配的文本 |
| `not_regex(r"(?i)admin")` | 文本与模式不匹配 |

例如，此表单检查联系人的电子邮件地址、可选网站以及必须使用 HTTPS 的回调 URL：

```rust
#[laravel::input]
pub struct UpdateContact {
    #[validate(required, email)]
    email: String,
    #[validate(url)]
    website: Option<String>,
    #[validate(url("https").message("Please enter an HTTPS callback URL."))]
    callback: Option<String>,
}
```

大多数时候，您不需要`ip`、`uuid`或`ulid`规则。使用其所保存的类型来声明该字段，例如 IP 地址的`std::net::IpAddr`、`Ipv4Addr`或`Ipv6Addr`，或者 ID 的`laravel::str::Uuid`或`laravel::str::Ulid`。 Laravel 按照匹配规则检查值的格式，并在格式错误时显示规则的错误消息。然后，您的处理函数会收到解析后的值：

```rust
use std::net::IpAddr;

use laravel::str::Uuid;

#[laravel::input]
pub struct StoreDevice {
    device_id: Uuid,
    address: IpAddr,
}
```

使用`String`字段上的规则，或要求 UUID 版本（`uuid(7)`）。

<a name="regular-expressions"></a>
#### 正则表达式

模式使用[Rust 正则表达式语法](https://docs.rs/regex/latest/regex/#syntax)，没有`/`分隔符。模式匹配文本中的任何位置，因此用`\A`和`\z`锚定它以匹配整个值：

```rust
#[laravel::input]
pub struct StoreProduct {
    #[validate(required, regex(r"\A[A-Z]{3}-[0-9]{4}\z"))]
    sku: String,
}
```

Rust的正则表达式语法不支持环视或反向引用。

<a name="presence-and-acceptance"></a>
### 存在和接受

| 属性 | 当字段为时通过 |
| --- | --- |
| `required` | 存在而不空。 `0`和`false`通过 |
| `filled` | 不为空，如果存在的话 |
| `present` | 存在，即使空着 |
| `missing` | 缺席。即使是`null`也会失败 |
| `prohibited` | 不存在或为空 |
| `accepted` | `"yes"`、`"on"`、`"1"`、`1`、`true`或`"true"` |
| `declined` | `"no"`、`"off"`、`"0"`、`0`、`false`或`"false"` |

空值是`null`、空白文本或空列表。与其他规则不同，这些规则检查缺失或为空的字段。当其中之一失败时，Laravel 会跳过该字段的后续规则。不这样做的一条规则是`prohibited`。如果用户不应该发送的字段也格式错误，则用户会看到这两个错误。要了解有关仅当另一个字段具有特定值（例如`required_if`）时才适用的规则的更多信息，请查看[条件规则](#conditional-rules)。

使用`accepted`作为用户必须勾选的复选框，例如接受您的服务条款。浏览器根本不会提交未选中的复选框，因此请提供可选复选框的`bool`字段`#[serde(default)]`。如果没有它，未选中的框将失败并显示“新闻通讯字段是必需的。”：

```rust
use laravel::hash::Password;

#[laravel::input]
pub struct Register {
    #[validate(required, email)]
    email: String,
    #[validate(required, password, confirmed)]
    password: Password,
    #[validate(accepted)]
    terms: bool,
    #[serde(default)]
    newsletter: bool,
}
```

<a name="database-records"></a>
### 数据库记录

`unique`检查表中是否没有行已经具有提交的值（例如，已使用的邮箱地址）。`exists`检查表格的某些行是否具有提交的值（例如用户选择的类别的 ID）。将每条规则通过[模型](models.md)栏进行检查：

```rust
use crate::models::{Category, Post, Tag};

#[laravel::input]
pub struct StorePost {
    #[validate(required, max_length(255), unique(Post::slug))]
    slug: String,
    #[validate(required, exists(Category::id))]
    category_id: i64,
    #[validate(bail, max_items(20), each(exists(Tag::id)))]
    tag_ids: Vec<i64>,
}
```

规则查询模型的[数据库连接](database.md)上的模型表。字段的类型必须与列的类型匹配，因此带有`exists(Category::id)`的`String`字段无法编译。

对于没有模型的表，传递表名，然后传递列名（`exists("categories", "id")`）。如果没有列名称，规则将使用字段的 Rust 名称，因此`slug`上的`unique("posts")`会检查`posts.slug`。表名始终查询默认连接。

每条规则检查一个值。要查看列表中的每个 ID，请使用`each(exists(..))`。每个项目运行一个查询，因此用`max_items`限制列表并添加`bail`，这会在任何查询运行之前停止太长的列表。

比较遵循列的排序规则。当行具有`taylor@example.com`时，具有不区分大小写排序规则的 MySQL 列会找到`Taylor@example.com`，而 PostgreSQL 和 SQLite 会精确比较文本。对于电子邮件地址等字段，请添加`#[transform(lowercase)]`以在验证和存储之前对值进行标准化，如[转换输入字段](#transforming-input-fields)所述。

<a name="ignoring-a-row"></a>
#### 忽略一行

当用户更新他们的个人资料时，他们当前的电子邮件地址已经在`users`表中，因此简单的`unique`规则将其报告为已占用。添加`ignore = user`跳过已登录用户的行：

```rust
#[laravel::input]
pub struct UpdateProfile {
    #[validate(required, email, unique(User::email, ignore = user))]
    email: String,
}
```

编辑另一条记录的页面也有同样的问题。在`PUT /teams/{team}`处，该团队自己的行已保留其当前名称。添加`ignore = route("team")`跳过URL命名的队伍：

```rust
use laravel::model::update;
use laravel::prelude::*;

use crate::models::Team;

#[laravel::input(fills = Team)]
#[validate(authenticated)]
pub struct UpdateTeam {
    #[validate(required, unique(Team::name, ignore = route("team")))]
    name: String,
}

// PUT /teams/{team}
pub async fn update(
    mut team: Team,
    Valid(input): Valid<UpdateTeam>,
) -> laravel::Result<Redirect> {
    update!(team { ..input }).await?;

    Ok(Redirect::back())
}
```

该规则以`team: Team`处理函数参数的方式查找团队，因此它也适用于使用 slug 的团队路由。如果省略参数名称，Laravel 将使用蛇形命名的模型名称。这里，`Team::name`告诉 Laravel 寻找`{team}`：

```rust
#[validate(required, unique(Team::name, ignore = route))]
```

`ignore = user`从会话中读取用户，因此需要带有会话或[请求认证守卫](authentication.md)的路由。当ID来自其他地方时，请在[`rules`功能](#adding-rules-from-the-request)中添加带有`Rule::unique(..).ignore(id)`的规则，或者检查您的处理函数中的记录并返回带有[`invalid!`](#adding-errors-after-validation)的错误。

<a name="filtering-rows"></a>
#### 过滤行

有时，只有某些行应该被计算在内，例如尚未存档的类别。 `filter`将`unique`或`exists`规则限制为满足[查询构建器条件](queries.md#conditions)的行。例如，此规则仅接受未存档的类别：

```rust
use crate::models::Category;

#[laravel::input]
pub struct StorePost {
    #[validate(required, exists(Category::id, filter = Category::archived_at.is_null()))]
    category_id: i64,
}
```

将条件与`&`、`|`、`!`组合，例如`filter = Category::active.eq(true) & !Category::hidden.eq(true)`。在表名中，写出`laravel::db::col`：`exists("categories", "id", filter = col("archived_at").is_null())`的条件。

在使用[路由模型绑定](models.md#route-model-binding)的路由上，例如`POST /projects/{project}/issues`，过滤器通常需要绑定模型。此处，问题的标签必须属于 URL 中的项目。要将列与该项目的键进行比较，请在条件中写入`route::<Project>("project")`。该规则找到`{project}`命名的项目，并将该列与其键进行比较：

```rust
use laravel::prelude::*;

use crate::models::{Label, Project};

#[laravel::input]
#[validate(authenticated)]
pub struct StoreIssue {
    #[validate(required, max_length(255))]
    title: String,
    #[serde(default)]
    #[validate(
        max_items(10),
        each(exists(
            Label::id,
            filter = Label::project_id.eq(route::<Project>("project")),
        )),
    )]
    label_ids: Vec<i64>,
}

// POST /projects/{project}/issues
pub async fn store(
    project: Project,
    Valid(input): Valid<StoreIssue>,
) -> laravel::Result<Redirect> {
    // Create the issue...

    Ok(Redirect::back())
}
```

另一个项目的标签失败并显示“所选 label_ids.0 无效”。

由于蛇形的情况下，`{project}`与`Project`相匹配，因此可以将`route::<Project>("project")`缩短为`route::<Project>()`：

```rust
#[validate(each(exists(
    Label::id,
    filter = Label::project_id.eq(route::<Project>()),
)))]
```

当条件需要非模型的路由参数时，请在[`rules`功能](#adding-rules-from-the-request)中添加规则。例如，如果邀请的电子邮件地址在路由中指定的团队中必须是唯一的，请读取路由参数并使用它过滤`Rule::unique`：

```rust
use laravel::prelude::*;
use laravel::validation::{Rule, Rules};

use crate::models::Member;

#[laravel::input]
#[validate(authenticated, rules = Self::rules)]
pub struct StoreInvitation {
    #[validate(required, email)]
    email: String,
}

impl StoreInvitation {
    async fn rules(&self, request: &Request, rules: Rules) -> laravel::Result<Rules> {
        let team: i64 = request.route_as("team")?;

        Ok(rules.field(
            "email",
            [Rule::unique(Member::email).filter(Member::team_id.eq(team))],
        ))
    }
}
```

`Rule::unique`和`Rule::exists`返回构建器，以便您可以链接`ignore`和`filter`等选项。由于构建器的类型与其他规则不同，因此请将其与元组而不是数组中的其他规则组合起来：

```rust
rules.field(
    "email",
    (
        Rule::max_length(255),
        Rule::unique(Member::email).filter(Member::team_id.eq(team)),
    ),
)
```

<a name="passwords"></a>
### 密码

当用户选择新密码（例如，在注册和密码重置表单上）时，你通常希望每个表单都强制执行相同的复杂性要求。`password`规则根据应用的默认密码规则验证字段：

```rust
use laravel::hash::Password;

#[laravel::input]
pub struct ResetPassword {
    #[validate(required, email)]
    email: String,
    #[validate(required, password, confirmed)]
    password: Password,
}
```

默认情况下，`password`规则需要至少 8 个字符。要在一处自定义应用程序的密码要求，请在`src/app.rs`中的`with_services`内注册`PasswordRule`：

```rust
use laravel::validation::PasswordRule;

Application::configure()
    .with_services(|app| {
        app.instance(PasswordRule::min(8).letters().mixed_case().numbers());
    })
```

| 方法 | 需要 |
| --- | --- |
| `PasswordRule::min(8)` | 至少 8 个字符 |
| `max(64)` | 最多 64 个字符 |
| `letters()` | 至少一个字母 |
| `mixed_case()` | 至少一个大写字母和一个小写字母 |
| `numbers()` | 至少一个数字 |
| `symbols()` | 至少一个符号，例如标点符号或空格 |

如果特定表单需要的要求与应用默认要求不同，例如管理员密码需要 12 个字符和一个符号，请将这些选项直接传递给`password`规则：

```rust
#[validate(required, password(min = 12, symbols), confirmed)]
password: Password,
```

<a name="current-password"></a>
### 当前密码

`current_password`检查该字段是否与登录用户的密码匹配。在更改用户密码或电子邮件地址的表单上使用它：

```rust
use laravel::hash::Password;

#[laravel::input]
pub struct UpdatePassword {
    #[validate(required, current_password)]
    current_password: Password,
    #[validate(required, password, confirmed)]
    password: Password,
}
```

该规则失败并显示“密码不正确”。对于密码错误和访客。与`ignore = user`一样，它从会话或[请求认证守卫](authentication.md)中读取用户。

将密码字段声明为`laravel::hash::Password`而不是`String`，就像此表单一样。 `Password` 将纯文本密码保留在日志之外，并且 Laravel 永远不会将其作为旧输入闪现到会话中。要了解更多信息，请查看哈希指南的[密码字段](hashing.md#password-fields)部分。

<a name="files"></a>
### 文件

要验证[上传的文件](requests.md#files)，请将其声明为`UploadedFile`字段并将文件的规则放在该字段上。然后，您的处理函数会在经过验证的结构中接收该文件，因此它可以存储该文件：

```rust
use laravel::http::UploadedFile;
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct UpdateProfile {
    #[validate(required, max_length(255))]
    name: String,
    #[validate(required, image, max_kilobytes(2048))]
    avatar: UploadedFile,
    #[validate(mimes("pdf"), max_kilobytes(10240))]
    resume: Option<UploadedFile>,
}

pub async fn update(Valid(form): Valid<UpdateProfile>) -> laravel::Result<Redirect> {
    let path = form.avatar.store("avatars").disk("public").await?;

    // Save the avatar's path...

    Ok(Redirect::back())
}
```

使用`Option<UploadedFile>`作为可选文件。对于名为`photos[]`的`<input type="file" multiple>`，使用`Vec<UploadedFile>`，规则检查每个文件。 `min_items`和`max_items`限制列表中包含的文件数量。

| 属性 | 当字段为时通过 |
| --- | --- |
| `file` | 上传的文件 |
| `image` | JPEG、PNG、GIF、BMP 或 WebP 图像 |
| `mimes("pdf", "video/*")` | 这些类型之一的文件，按扩展名 (`pdf`) 或 MIME 类型命名（`video/*`对于任何视频） |
| `extensions("csv")` | 名称具有以下扩展名之一的文件 |
| `min_kilobytes(10)` | 至少 10 KB 的文件 |
| `max_kilobytes(2048)` | 最多 2,048 KB 的文件 |

`image`和`mimes`检查文件的内容，而不是用户指定的名称，因此重命名的文本文件会失败`image`。 SVG 失败了`image`，因为 SVG 可以携带脚本。

诸如 CSV 之类的文本格式的内容中没有任何内容可以识别它，因此`mimes("csv")`拒绝每个 CSV 文件。改为用`extensions`检查这些文件。它只查看文件名的末尾（如`.csv`），因此无法判断名为`contacts.csv`的文件是否真的是 CSV。

[`LimitUploads`](middleware.md#body-size)中间件会在验证读取之前拒绝太大的表单，因此将其限制设置为高于最大的`max_kilobytes`。

<a name="conditional-rules"></a>
## 条件规则

有些字段仅当另一个字段具有特定值时才重要。当客户想要送货时，需要提供送货地址，此时取货指令就没有意义。将这些字段声明为`Option`，这样当它们的条件不适用时它们可能会不存在：

```rust
#[laravel::input]
pub struct StoreShipment {
    #[validate(required, one_of(["ship", "pickup"]))]
    delivery: String,
    #[validate(required_if(delivery, "ship"))]
    address: Option<String>,
    #[validate(prohibited_if(delivery, "ship"))]
    pickup_notes: Option<String>,
}
```

| 属性 | 该字段是必填字段，或者必须为空 |
| --- | --- |
| `required_if(delivery, "ship")` | 当`delivery`为`ship`时必填 |
| `required_unless(delivery, "pickup")` | 必填，除非`delivery`为`pickup` |
| `required_with(phone, email)` | 当任何字段不为空时为必填 |
| `required_with_all(phone, email)` | 当所有字段都不为空时为必填项 |
| `required_without(phone, email)` | 当任何字段为空时必填 |
| `required_without_all(phone, email)` | 当所有字段为空时为必填项 |
| `required_if_accepted(terms)` | 字段为[已接受](#presence-and-acceptance)时必填 |
| `required_if_declined(terms)` | 当该字段被拒绝时需要 |
| `prohibited_if(delivery, "pickup")` | `delivery`为`pickup`时为空 |
| `prohibited_unless(delivery, "ship")` | 除非`delivery`为`ship`，否则为空 |
| `prohibited_if_accepted(terms)` | 当字段被接受时为空 |
| `prohibited_if_declined(terms)` | 当字段被拒绝时为空 |
| `prohibits(phone, email)` | 当此字段不为空时，其他字段必须为空 |
| `accepted_if(delivery, "ship")` | 当`delivery`为`ship`时接受 |
| `declined_if(delivery, "ship")` | 当`delivery`为`ship`时拒绝 |

要检查字段是否已提交（无论其值如何），请使用`present_if`、`present_unless`、`present_with`、`present_with_all`、`missing_if`、`missing_unless`、`missing_with`或`missing_with_all`。

条件规则命名的字段与规则属于同一结构。因此，当表单发送地址列表时，每个地址都会检查自己的国家/地区。在此示例中，美国的地址必须有州，而加拿大的地址则不需要：

```rust
#[laravel::input]
pub struct StoreShipments {
    #[validate(required)]
    addresses: Vec<Address>,
}

#[laravel::input]
pub struct Address {
    #[validate(required)]
    country: String,
    #[validate(required_if(country, "US"))]
    state: Option<String>,
}
```

要检查嵌套结构内的字段，请通过结构的字段路径引用它。例如，当该订单的送货地址位于美国时，需要提供电话号码：

```rust
#[laravel::input]
pub struct StoreOrder {
    shipping: Address,
    #[validate(required_if(shipping.country, "US"))]
    phone: Option<String>,
}
```

条件规则通过其Rust名称引用其他字段，即使请求以其他名称发送该字段也是如此。例如，JavaScript 客户端可能发送`shippingCountry`和`phoneNumber`，其中`#[serde(rename_all = "camelCase")]`映射到结构体的`shipping_country`和`phone_number`字段。规则仍然写`shipping_country`，并且在编译时检查字段路径的每一段，因此拼写错误的字段将无法编译：

```rust
#[laravel::input]
#[serde(rename_all = "camelCase")]
pub struct StoreOrder {
    shipping_country: String,
    #[validate(required_if(shipping_country, "US"))]
    phone_number: Option<String>,
}
```

你在代码中添加的规则（例如在[`rules`功能](#adding-rules-from-the-request)中）直接作用于请求的输入，因此它们在请求发送字段时命名字段（如`"phoneNumber"`）。

如果输入值与数组中的任何值匹配，则将数组传递给`prohibited_unless`以跳过禁止：

```rust
#[laravel::input]
pub struct UpdateOrder {
    status: String,
    #[validate(prohibited_unless(status, ["shipped", "delivered"]))]
    tracking_number: Option<String>,
}
```

规则比较的值必须完全匹配，因此当请求发送`"us"`时，`required_if(country, "US")`不适用。

布尔值和数字更加宽容。 HTML 表单将每个值作为文本发送，因此选中的复选框以`"on"`而不是`true`形式到达。 Laravel 考虑到了这一点，因此无论 JSON 客户端发送`true`还是表单发送`"on"`，`required_if(enabled, true)`都适用。同理，`required_if(count, 2)`同时匹配`2`和`"2"`。

<a name="nested-objects"></a>
## 嵌套对象

有时，请求将相关字段嵌套在对象内，例如结帐的送货地址和帐单地址。JSON 客户端将每个地址作为对象 (`{"shipping": {"city": "Chicago"}}`) 发送，HTML 表单用括号 (`<input name="shipping[city]">`) 命名地址的字段。Laravel 两者读成同形。

要验证嵌套对象，请将其声明为其自己的标记为`#[laravel::input]`的结构，就像`Address`结构一样。然后，该类型的字段 (`shipping: Address`) 使用`Address`结构的规则检查嵌套对象：

```rust
#[laravel::input]
pub struct StoreOrder {
    shipping: Address,
    billing: Option<Address>,
}

#[laravel::input]
pub struct Address {
    #[validate(required, max_length(255))]
    street: String,
    #[validate(required)]
    city: String,
    country: String,
    #[validate(required_if(country, "US"))]
    postal_code: Option<String>,
}
```

如果送货地址缺少其城市，Laravel 会在`shipping.city`下报告错误，因此你的表单可以将其显示在正确的输入旁边。`billing`字段是`Option`，因此客户可以省略帐单地址（例如，在送货地址进行帐单支付）。当请求确实包含帐单地址时，Laravel 会使用相同的`Address`规则对其进行检查。

只需`StoreOrder`需要说明谁可以提交表格（例如，用`#[validate(anyone)]`）。`Address`结构体没有，因为 Laravel 只将其作为订单的一部分进行检查。

当您接受嵌套对象作为映射而不是结构体时，您可以使用`allowed_keys`和`required_keys`来限制其键。例如，您可能允许联系人的`name`和`email`，同时拒绝任何其他键，并要求`email`键始终存在（即使其值为`null`）：

```rust
use std::collections::HashMap;

#[laravel::input]
#[validate(anyone)]
pub struct UpdateContact {
    #[validate(allowed_keys("name", "email"), required_keys("email"))]
    contact: HashMap<String, Option<String>>,
}
```

映射值支持与列表相同的每条目验证。值为`#[laravel::input]`结构的`HashMap`或`BTreeMap`会使用该结构的规则验证每个条目，`each(...)`将规则应用于字符串、数字或文件映射中的每个值。例如，提交每种语言的翻译标题（`titles[en]`、`titles[fr]`）的表单可能会限制每个标题的长度：

```rust
use std::collections::HashMap;

#[laravel::input]
#[validate(anyone)]
pub struct StorePost {
    #[validate(required, each(required, max_length(255)))]
    titles: HashMap<String, String>,
}
```

Laravel 报告其键下的值的错误（例如，`titles.fr`）。

<a name="validating-lists"></a>
## 验证列表

许多表单都会发送列表，例如订单中的项目或帖子上的标签。标记为`#[laravel::input]`的结构体的`Vec`字段使用该结构体的规则验证每个项目。对于文本或数字列表，将每一项的规则放入`each(...)`中：

```rust
use crate::models::Product;

#[laravel::input]
pub struct StoreOrder {
    #[validate(required, max_items(50))]
    items: Vec<OrderItem>,
    #[validate(max_items(10), distinct, each(required, max_length(50)))]
    tags: Vec<String>,
}

#[laravel::input]
pub struct OrderItem {
    #[validate(required, exists(Product::id))]
    product_id: i64,
    #[validate(required, min_value(1))]
    quantity: u32,
}
```

`each(...)`之外的规则适用于列表本身，因此`required`拒绝空列表。Laravel 以“点”表示法报告项目的错误，以及该项目在列表中的位置：`items.2.quantity`表示第三个项目的数量，或`tags.3`表示第四个标签。表单提交带括号（`tags[]=rust`或`items[0][quantity]=2`）的列表，JSON 客户端发送数组。

| 属性 | 当列表通过时 |
| --- | --- |
| `min_items(1)` | 至少有 1 件商品 |
| `max_items(10)` | 最多有 10 件商品 |
| `distinct` | 没有重复的项目 |
| `distinct(email)` | 没有两项具有相同的`email` |
| `contains(["editor", "reviewer"])` | 包括列出的每一个值 |
| `doesnt_contain(["admin", "owner"])` | 不包含任何列出的值 |
| `list` | 有按键`0`、`1`、`2`、依此类推 |

`Option<Vec<T>>`接受缺失列表，`Vec<Option<T>>`接受`null`项。

<a name="contains-and-distinct"></a>
### 包含与去重校验

`contains`、`doesnt_contain`和`distinct`严格比较区分大小写的文本和无类型的 JSON 值。在数字或布尔集合（例如`Vec<u64>`或`Vec<bool>`）上，它们比较解码后的数字或布尔值，以便`"1"`和`1`匹配：

```rust
#[laravel::input]
pub struct UpdateRoles {
    #[validate(required, contains(["member"]), doesnt_contain(["owner"]), distinct)]
    roles: Vec<String>,
}
```

有时，每一项只有一个字段必须不同。例如，当表单邀请多人加入团队时，两个被邀请者可能共享一个名称，但每个人都需要自己的邮箱地址。`distinct` 本身会比较整个项目，因此它不会捕获共享地址但姓名不同的两个受邀者。将字段命名为`distinct`以仅比较该字段：

```rust
#[laravel::input]
pub struct StoreInvites {
    #[validate(required, max_items(50), distinct(email))]
    invitees: Vec<Invitee>,
}

#[laravel::input]
pub struct Invitee {
    #[validate(required, max_length(255))]
    name: String,
    #[validate(required, email)]
    email: String,
}
```

如果第一个和第三个被邀请者的地址相同，Laravel 会为`invitees.0.email`和`invitees.2.email`添加一个错误，这样你的页面就可以标记每一个。`distinct(email)`跳过该字段留空的项目。要单独检查第二个字段，请添加另一个规则，如`distinct(email), distinct(phone)`中所示。

<a name="custom-messages-and-labels"></a>
## 自定义消息和标签

每个内置规则都有一条英文消息，其中填写了字段名称，例如“邮件字段为必填项”。要在消息中显示不同的名称（例如“邮箱地址”而不是“邮件”），请设置字段的`label`。要替换规则的消息，请将`.message(...)`直接链接到规则上：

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

现在，丢失的邮件显示为“请输入你的邮箱地址。”，无效的邮件显示为“邮箱地址字段必须是有效的邮箱地址”。标签仅更改消息，而不更改`errors`中的字段键。要以用户的语言显示消息和标签，请按照[本地化](localization.md#validation-messages)指南所述添加其翻译。

当规则的消息提到另一个字段时，它也会使用该字段的标签。例如，如果`starts_on`具有标签“到达日期”，而`ends_on`具有标签“出发日期”，则`ends_on`上的`after(starts_on)`规则失败，并显示“出发日期字段必须是到达日期之后的日期”。

对于列表，在字段中放置检查整个列表的规则（如`distinct`）。将检查一项的规则放入`each(...)`内。你可以为任一类型的规则提供自定义消息，并且可以将`.label(...)`链接到`each(...)`来命名项目：

```rust
#[laravel::input]
pub struct StoreArticle {
    #[validate(
        max_items(10).message("Choose at most :max tags."),
        distinct.message("Choose a different name for each tag."),
        each(
            required.message("Tag #:position can't be blank."),
            max_length(50).message(":Attribute #:position must be at most :max characters."),
        )
        .label("tag"),
    )]
    tags: Vec<String>,
}
```

消息可以使用这些占位符：

| 占位符 | 价值 |
| --- | --- |
| `:attribute` | 字段的显示名称。未指定时，将字段名拆成单词，例如`last_name`显示为“last name”。 |
| `:Attribute`, `:ATTRIBUTE` | 首字母大写或大写的标签 |
| `:min`, `:max`, `:digits` | 规则的限制或位数 |
| `:other`, `:date` | 规则所比较的字段的标签 |
| `:value`, `:values` | 与规则比较的一个或多个值 |
| `:format` | `date_format`的格式 |
| `:index`, `:position` | 列表项的索引（从 0 开始）或其位置（从 1 开始） |

即使没有规则，字段的类型也会检查其值。例如，`u32`字段拒绝`"two"`，`Uuid`字段拒绝非 UUID 的文本。要替换该检查的消息，请在字段中设置`invalid`（或将`.invalid(...)`链接到`each(...)`以获取列表项）：

```rust
use laravel::str::Uuid;

#[laravel::input]
pub struct StoreTickets {
    #[validate(invalid = "Enter a whole number of tickets.")]
    quantity: u32,
    #[validate(invalid = "That event ID isn't valid.")]
    event_id: Uuid,
}
```

`invalid`消息仅替换不适合字段类型的值的消息。你声明的规则（`required`、`max_length`等）的失败会保留自己的消息。

<a name="custom-rules"></a>
## 自定义规则

当内置规则不涵盖检查时，请编写您自己的规则。实现`ValidationRule`并使用`#[validate(...)]`中的规则。您不在任何地方注册它：

```rust
use laravel::validation::{Field, RuleError, ValidationRule};

pub struct Slug;

impl ValidationRule for Slug {
    async fn validate(&self, field: &Field<'_>) -> Result<(), RuleError> {
        match field.value.and_then(|value| value.as_str()) {
            Some(value) if value.chars().all(|c| c.is_ascii_lowercase() || c == '-') => Ok(()),
            _ => Err(field.reject("The :attribute field must be a slug.")),
        }
    }
}

#[laravel::input]
pub struct StoreArticle {
    #[validate(required, max_length(100), Slug)]
    slug: String,
}
```

自定义规则是任何 Rust 表达式，例如`Slug`、`my_package::Slug`或`Slug::new().max_length(50)`。要在代码中添加 1（例如在[`rules`功能](#adding-rules-from-the-request)中），请用`Rule::custom(Slug)`将其扩展包起来。

`Field`给出规则需要检查的内容：

- `value`为提交的`InputValue`，缺少字段时为`None`。它保存文本、数字、布尔值、数组、对象和上传的文件等，因此自定义规则可以使用`value.as_file()`检查文件或使用`value.as_str()`读取文本。
- `name`是字段的路径（例如`items.7.slug`）。
- `get("other")`读取同一结构体的另一个字段，或者当请求未发送时`None`。在地址列表或 map 中，`get("country")`读取同一地址的国家/地区。使用“点”表示法进入嵌套对象（`get("shipping.country")`）。
- `input`是整个请求的输入，用于读取当前对象之外的字段，例如列表条目内部的顶级字段。

`get`和`input`都在请求发送时命名字段（例如，`"shippingCountry"`表示具有`#[serde(rename_all = "camelCase")]`的结构），并返回`InputValue`值。例如，此规则读取它检查的地址的国家/地区：

```rust
impl ValidationRule for PostalCode {
    async fn validate(&self, field: &Field<'_>) -> Result<(), RuleError> {
        let country = field.get("country").and_then(|value| value.as_str());

        // Check the postal code's format for the country...

        Ok(())
    }
}
```

返回`Ok(())`接受该值，或返回`Err(field.reject(message))`拒绝该值。 Laravel 在您的规则消息中填写这些占位符：

| 占位符 | 价值 |
| --- | --- |
| `:attribute` | 字段的标签，或其文字名称，因此`postal_code`读取“邮政编码” |
| `:Attribute`, `:ATTRIBUTE` | 名称相同但首字母大写或大写 |
| `:index`, `:position` | 对于列表中的项目，其索引从 0 开始，或者其位置从 1 开始 |

要添加您自己的占位符，请构建一个`Message`并为每个占位符赋予一个值`with`。例如，`PostalCode`规则可能会指定邮政编码格式不匹配的国家/地区：

```rust
use laravel::validation::Message;

return Err(field.reject(
    Message::new("The :attribute doesn't match the format for :country.")
        .with("country", country),
));
```

要替换某个字段的自定义规则消息，请将`.message(...)`链接到该规则上，就像处理内置规则一样。替换也可以使用您的规则的占位符：

```rust
#[validate(required, Slug.message("Choose a valid :attribute."))]
slug: String,
```

与大多数内置规则一样，自定义规则会跳过缺失字段、空白字符串以及可空字段上的`null`。要检查这些值，请从规则的`implicit`方法返回`true`。

<a name="deserializing-field-values"></a>
#### 反序列化字段值

如果你的规则比较一个对象中的多个值，你可以使用`deserialize`将该对象读取为结构体。例如，价格范围可能以 JSON 中的数字或表单中的文本形式到达。Laravel 解码最小值和最大值时都接受整数：

```rust
#[derive(Deserialize)]
struct Range {
    min: u32,
    max: u32,
}

struct Ordered;

impl ValidationRule for Ordered {
    async fn validate(&self, field: &Field<'_>) -> Result<(), RuleError> {
        let Some(value) = field.value else {
            return Ok(());
        };

        let range = value.deserialize::<Range>()
            .map_err(|_| field.reject("Enter two whole numbers."))?;

        if range.min > range.max {
            return Err(field.reject("The minimum exceeds the maximum."));
        }

        Ok(())
    }
}
```

<a name="async-rules"></a>
### 异步检查

规则是异步的，因此规则可能会查询数据库或发送 HTTP 请求，并以`?`返回其错误。假设您的应用程序保留了不接受注册的`BlockedDomain`电子邮件域模型。 `unique(BlockedDomain::domain)`规则会将整个地址与列进行比较，因此该规则仅查找`@`之后的部分：

```rust
use laravel::validation::{Field, RuleError, ValidationRule};

use crate::models::BlockedDomain;

pub struct AllowedEmailDomain;

impl ValidationRule for AllowedEmailDomain {
    async fn validate(&self, field: &Field<'_>) -> Result<(), RuleError> {
        let Some((_, domain)) = field
            .value
            .and_then(|value| value.as_str()?.rsplit_once('@'))
        else {
            return Ok(());
        };

        let blocked = BlockedDomain::query()
            .filter(BlockedDomain::domain.eq(domain.to_lowercase()))
            .exists()
            .await?;

        if blocked {
            return Err(field.reject("The :attribute uses a domain we don't accept."));
        }

        Ok(())
    }
}

#[laravel::input]
pub struct Register {
    #[validate(bail, required, email, AllowedEmailDomain)]
    email: String,
}
```

首先放置廉价规则并添加`bail`，这样已经无效的输入永远不会到达查询。以`?`返回的错误（例如数据库中断）会停止验证并到达错误处理函数，而不是显示为字段错误。

<a name="testing"></a>
## 测试

应用程序的[测试客户端](testing.md)有验证错误的断言。他们从 JSON 响应或重定向后的会话中读取错误：

```rust
use laravel::testing::prelude::*;

#[laravel::test]
async fn a_post_needs_a_title(app: Application) {
    app.post("/posts")
        .json(json!({ "title": "", "body": "Hello, world." }))
        .await
        .assert_status(422)
        .assert_invalid(&["title"])
        .assert_invalid_messages(&[("title", "required")])
        .assert_valid(&["body"]);
}
```

`assert_invalid_messages`检查每个字段是否有包含文本的错误。 `assert_valid(&[])`检查是否有任何错误。对于带有[几种形式](#pages-with-several-forms)的页面，用`assert_invalid_in("login", &["email"])`检查命名表单的错误。

验证失败的浏览器表单将返回到其来源页面。因此，要测试表单，请发送请求`from`该页面，然后检查重定向、错误以及 Laravel 闪现到会话的输入：

```rust
app.post("/posts")
    .from("/posts/create")
    .form([("title", ""), ("body", "Hello, world.")])
    .await
    .assert_redirect_back_with_errors(&["title"])
    .assert_session_has_input("body", "Hello, world.");
```

要了解更多信息，请查看测试指南的[重定向回来](testing.md#redirecting-back)部分。
