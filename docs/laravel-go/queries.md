# 查询构造器

- [简介](#introduction)
- [运行查询](#running-queries)
    - [检索行](#retrieving-rows)
    - [聚合值](#aggregates)
    - [分块和流式传输](#chunking-and-streaming)
- [选择语句](#select-statements)
- [条件](#conditions)
    - [比较列和值](#comparing-columns-and-values)
    - [组合条件](#combining-conditions)
    - [列表和范围](#lists-and-ranges)
    - [子查询与 EXISTS](#subqueries-and-exists)
    - [JSON 列](#json-columns)
    - [日期](#dates)
    - [全文检索](#full-text-search)
    - [向量相似度](#vector-similarity)
- [排序、分组、限制和偏移](#ordering-grouping-limit-and-offset)
- [条件子句](#conditional-clauses)
- [加入](#joins)
- [UNION 联合查询](#unions)
- [原始表达式](#raw-expressions)
- [插入记录](#inserts)
    - [更新插入](#upserts)
- [更新](#updates)
    - [更新或插入](#update-or-insert)
    - [根据其他数据源更新](#updating-from-another-source)
- [删除](#deletes)
- [连接与事务](#connections-and-transactions)
    - [悲观锁](#pessimistic-locking)
- [调试](#debugging)

<a name="introduction"></a>
## 简介

大部分数据库操作都可以归结为读写记录，例如列出最新帖子、统计订单或归档不再活跃的记录。查询构造器允许你通过调用 Go 方法编写查询，并将结果读取到自定义结构体中。

Laravel 为您的数据库编写 SQL，将每个值绑定为参数，并使用与[原始查询](database.md#running-queries)相同的连接、只读副本和事务在 PostgreSQL、MySQL、MariaDB 或 SQLite 上运行查询。因为[模型](models.md)建立在查询构建器的基础上，所以该页面上的读取、更新和删除也适用于模型查询。

您可以使用`db.Table`开始查询表。它返回`*db.Query`，因此您可以在使用`Get`等方法运行查询之前将子句链接到查询上。例如，此处理函数列出了十个最受欢迎的已发布帖子：

```go
// handlers/posts/posts.go
package posts

import (
	"time"

	"go.laravel.com/db"
	"go.laravel.com/web"
)

type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Votes       int64      `json:"votes"`
	PublishedAt *time.Time `json:"published_at"`
}

func Index(r *web.Request) *web.Response {
	posts, err := db.Table("posts").
		WhereGt("votes", 100).
		WhereNotNull("published_at").
		OrderByDesc("votes").
		Limit(10).
		Get[Post](r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts)
}
```

`Get`返回行切片，按名称将列与字段匹配，如[将行映射到结构](database.md#mapping-rows-to-structs)所述。

查询是一个普通的 Go 值。每个子句方法都会返回一个新查询，并保持原始查询不变，因此你可以存储查询，将其传递给函数，然后多次运行它。在你调用采用上下文（`Get`、`Count`或`Update`）的方法之前，没有任何内容到达数据库。在处理函数中，传递请求`r`。在工作、命令或你自己的职能中，传递它收到的`context.Context`。查询在上下文携带的数据库上运行，并连接上下文所在的任何[事务](#connections-and-transactions)：

```go
published := db.Table("posts").WhereNotNull("published_at")

total, err := published.Count(ctx)
if err != nil {
	return err
}

posts, err := published.OrderByDesc("votes").Limit(20).Get[Post](ctx)
```

<a name="running-queries"></a>
## 运行查询

<a name="retrieving-rows"></a>
### 检索行

这些方法中的每一个都运行查询并将其读取的内容扫描到您在括号中命名的类型中：

| 方法 | 退货 |
| --- | --- |
| `Get[T](ctx)` | 每一行，如`[]T` |
| `First[T](ctx)` | 第一行，为`T`。没有一行是`*db.NotFoundError` |
| `Find[T](ctx, id)` | `id`列等于`id`的行，为`T`。没有一行是`*db.NotFoundError` |
| `Sole[T](ctx)` | 唯一匹配的行，为`T`。没有一行是`*db.NotFoundError`，有几行是`*db.MultipleRowsError` |
| `Value[V](ctx, column)` | 第一行的一列。没有一行是`*db.NotFoundError` |
| `Pluck[V](ctx, column)` | 每行一列，如`[]V` |
| `Exists(ctx)` | 是否有行匹配 |

例如，您可能会读取用户的电子邮件地址或精选帖子的标题：

```go
email, err := db.Table("users").WhereEq("name", "Taylor").Value[string](ctx, "email")

titles, err := db.Table("posts").WhereEq("featured", true).Pluck[string](ctx, "title")
```

对于可能为`NULL`的列，读取`Value[*string]`这样的指针，对于`NULL`来说就是`nil`。（扫描到现有指针时，`GetInto`、`FirstInto`、`FindInto`和`SoleInto`接受指针目标。）

`*db.NotFoundError`响应`404`，因此显示一条记录的处理函数将错误传递给`web.Fail`并且不需要自己进行检查。向`Find`传递`r.PathInt`中的整数，而不是`r.PathValue`中的字符串，因为 PostgreSQL 拒绝像`hello`这样的非数字文本作为整数列，并且请求失败，并显示`500`而不是`404`：

```go
func Show(r *web.Request) *web.Response {
	id, err := r.PathInt("post")
	if err != nil {
		return web.Fail(err)
	}

	post, err := db.Table("posts").Find[Post](r, id)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

<a name="aggregates"></a>
### 聚合值

`Count`和`CountDistinct`返回`int`。 `Sum`、`Avg`、`Min`和`Max`以括号中的类型返回列的聚合：

```go
users, err := db.Table("users").Count(ctx)

votes, err := db.Table("posts").WhereEq("user_id", 42).Sum[int64](ctx, "votes")

rating, err := db.Table("reviews").Avg[*float64](ctx, "stars")

buyers, err := db.Table("orders").WhereMonth("created_at", "=", 11).CountDistinct(ctx, "user_id")
```

当没有行匹配时，`Sum`返回`0`，但`Avg`、`Min`和`Max`返回`NULL`。如果查询可能没有匹配到任何行，则从这些方法中读取一个指针（例如`Max[*int64]`），即`NULL`对应的`nil`。

将`decimal`列（例如订单总计）求和为[`numeric.Decimal`](database.md#dates-times-and-decimals)，从而保留`float64`四舍五入的每个数字：

```go
import "go.laravel.com/numeric"

revenue, err := db.Table("orders").WhereEq("status", "paid").Sum[numeric.Decimal](ctx, "total")
```

<a name="chunking-and-streaming"></a>
### 分块和流式传输

当你需要处理数千行时，你不希望它们同时全部存储在内存中。`ChunkByID`返回按唯一非空键（例如整数、UUID、ULID 或字符串）排序的行页的迭代器。每个页面在前一页的最后一个键之后开始，因此循环可能会更新或删除它读取的行。在括号中给出行类型：

```go
type User struct {
	ID    int64
	Email string
}

inactive := db.Table("users").WhereEq("active", false)

for users, err := range inactive.ChunkByID[User](ctx, 100, "id") {
	if err != nil {
		return err
	}

	ids := make([]int64, len(users))
	for i, user := range users {
		ids[i] = user.ID
	}

	_, err = db.Table("users").
		WhereIn("id", ids).
		Update(ctx, db.Values{"archived": true})
	if err != nil {
		return err
	}
}
```

要从最高到最低移动按键，请使用`ChunkByIDDesc`。 `LazyByID`和`LazyByIDDesc`采用相同的参数并一次生成一行，同时仍然一次查询一页：

```go
for user, err := range db.Table("users").LazyByIDDesc[User](ctx, 500, "id") {
	if err != nil {
		return err
	}

	fmt.Println(user.ID, user.Email)
}
```

`Chunk(ctx, size)`页用限制和偏移代替，因此查询需要`OrderBy`。仅当循环不更改匹配的行时才使用它。 `Cursor`流式传输一个查询的每一行并保持其连接直到循环结束。在事务内部，游标循环内的查询失败并显示`db.ErrCursorOpen`，因此当循环需要写入时，首先读取带有`Get`的行。

<a name="select-statements"></a>
## 选择语句

您可能并不总是想从数据库表中选择每一列。使用`Select`命名您需要的列，包括可选的`as`别名，使用`Distinct`仅返回唯一的行。每次调用`Select`都会添加到查询已读取的列中：

```go
type author struct {
	ID     int64
	Author string
}
authors, err := db.Table("users").Select("id", "users.name as author").Get[author](ctx)

roles, err := db.Table("users").Distinct().Pluck[string](ctx, "role")
```

Laravel 引用您传递给`Select`的每个名称，因此`Select("count(*)")`读取名为`count(*)`的列。要选择表达式，请使用`SelectRaw`：

```go
type userTotal struct {
	UserID        int64
	LifetimeTotal int64
}
totals, err := db.Table("orders").
	Select("user_id").
	SelectRaw("sum(total) as lifetime_total").
	GroupBy("user_id").
	Get[userTotal](ctx)
```

> [!WARNING]
> 尽管 Laravel 引用每个表和列名以防止 SQL 注入，但将不受信任的请求输入作为列名传递仍然会暴露用户不应读取或排序的列。在将用户提供的列名传递给查询之前，始终根据显式允许列表验证用户提供的列名。

<a name="conditions"></a>
## 条件

<a name="comparing-columns-and-values"></a>
### 比较列和值

使用运算符辅助方法进行常见比较，或者当您想显式传递运算符时使用`Where`：

```go
db.Table("users").WhereEq("active", true).WhereGe("votes", 100)

db.Table("users").Where("votes", ">=", 100)
```

| 帮手 | `Or` 帮手 | 操作员 | SQL |
| --- | --- | --- | --- |
| `WhereEq(column, value)` | `OrWhereEq` | `=` | `=` |
| `WhereNe(column, value)` | `OrWhereNe` | `<>`, `!=` | `<>` |
| `WhereLt(column, value)` | `OrWhereLt` | `<` | `<` |
| `WhereLe(column, value)` | `OrWhereLe` | `<=` | `<=` |
| `WhereGt(column, value)` | `OrWhereGt` | `>` | `>` |
| `WhereGe(column, value)` | `OrWhereGe` | `>=` | `>=` |
| `Where(column, "like", value)` | `OrWhere` | `like`, `not like` | `like`, `not like` |

使用任何其他运算符的查询在运行时都会失败，因此来自变量的运算符无法注入 SQL。

`Where`的值始终是绑定参数，因此永远不会将其中的字符串读取为列名。要比较同一行的两列（例如，创建后编辑的帖子），请使用`WhereColumn`：

```go
db.Table("posts").WhereColumn("updated_at", ">", "created_at")
```

`like`运算符在 MySQL 和 SQLite 上忽略大小写，但在 PostgreSQL 上则不然，其中`T%`与`taylor`不匹配。对于在每个数据库上表现相同的模式，请使用`WhereLike`，其最后一个参数表示大小写是否重要。搜索框通常忽略大小写，而优惠券代码可能不会，所以`SUMMER25`和`summer25`是不同的代码：

```go
db.Table("users").WhereLike("name", "%taylor%", false)
db.Table("coupons").WhereLike("code", "SUMMER%", true)
```

`WhereNotLike`采用相同的参数并保留不匹配的行。 `OrWhereLike`和`OrWhereNotLike`将其条件与`or`连接起来。

对于搜索框，使用`WhereContains`查找列中任意位置的文本，忽略大小写。它按字面意思处理`%`和`_`，因此搜索`50%`将不会匹配`500`：

```go
db.Table("offers").WhereContains("title", "50%")
```

`WhereNull`检查`NULL`，`WhereNotNull`检查`IS NOT NULL`。与`nil`相比，如`Where("deleted_at", "=", nil)`，还写`is null`：

```go
db.Table("users").WhereNotNull("email_verified_at")
```

在 SQL 中，`Where("team_id", "<>", 2)`会忽略`team_id`为`NULL`的行。当您想要包含这些行时，请使用`WhereDistinctFrom`，它将`NULL`视为其自己的值。 `WhereNotDistinctFrom`是它的相反数，即`NULL`与`NULL`匹配的等式：

```go
var teamID *int64 // nil for users without a team

db.Table("users").WhereDistinctFrom("team_id", 2)
db.Table("users").WhereNotDistinctFrom("team_id", teamID)
```

对于没有方法的数据库特定运算符，例如 PostgreSQL 的正则表达式运算符（`~*`），请用[`WhereRaw`](#raw-expressions)编写条件：

```go
db.Table("users").WhereRaw("email ~* ?", pattern)
```

<a name="combining-conditions"></a>
### 组合条件

每个`Where`添加一个与`and`连接的条件，`OrWhere`添加一个与`or`连接的条件。它们按照 SQL 的方式进行分组，其中`and`位于`or`之前，因此`Where(a).OrWhere(b).Where(c)`的计算结果为`a or (b and c)`。要自己对条件进行分组，请将函数传递给`WhereGroup`，该函数将函数添加的条件包装在括号中：

```go
posts := db.Table("posts").
	WhereNotNull("published_at").
	WhereGroup(func(q *db.Query) *db.Query {
		return q.WhereEq("featured", true).OrWhereGe("votes", 50)
	})
```

```sql
select * from "posts" where "published_at" is not null and ("featured" = $1 or "votes" >= $2)
```

`OrWhereGroup`与`or`一起加入其组。当查询除了`OrWhere`之外还有其他条件时，将`OrWhere`放在一个组中，这样共享函数稍后添加的条件仍然适用于每一行。

<a name="lists-and-ranges"></a>
### 列表和范围

`WhereIn`保留值在切片中的行，`WhereNotIn`保留值不在切片中的行。空切片不匹配`WhereIn`中的任何行，以及`WhereNotIn`中的每一行：

```go
ids := []int64{3, 7, 42}

db.Table("users").WhereIn("id", ids)
db.Table("posts").WhereNotIn("status", []string{"draft", "archived"})
```

`WhereBetween`保留值在包含范围内的行：

```go
db.Table("users").WhereBetween("votes", 1, 100)
```

<a name="subqueries-and-exists"></a>
### 子查询与 EXISTS

您可以将另一个查询传递给`WhereIn`和`WhereNotIn`来过滤子查询的结果，或者作为`Where`中的值与子查询的单个值进行比较。用`db.Table`构建子查询，并省略运行它的方法：

```go
following := db.Table("follows").Select("followed_id").WhereEq("follower_id", 42)

feed := db.Table("posts").WhereIn("user_id", following)

largest := db.Table("orders").SelectRaw("max(total)")

biggestOrders := db.Table("orders").WhereEq("total", largest)
```

当您想将子查询放在比较的左侧时，请使用`WhereSub`。子查询通过表名引用外部查询的列，并带有`WhereColumn`。例如，此查询检索计划名为`"Pro"`的所有用户：

```go
plan := db.Table("plans").Select("name").WhereColumn("plans.id", "=", "users.plan_id")

proUsers := db.Table("users").WhereSub(plan, "=", "Pro")
```

要选择子查询的值作为列，请使用带别名的`SelectSub`。例如，此查询选择每个用户的姓名及其帖子总数作为`posts_count`：

```go
posts := db.Table("posts").SelectRaw("count(*)").WhereColumn("posts.user_id", "=", "users.id")

type author struct {
	Name       string
	PostsCount int64
}
authors, err := db.Table("users").Select("name").SelectSub(posts, "posts_count").Get[author](ctx)
```

要按子查询的值对行进行排序，请使用`OrderBySub`或`OrderBySubDesc`。例如，此查询按最近登录的方式列出用户，从最后登录的用户开始：

```go
lastLogin := db.Table("logins").
	SelectRaw("max(created_at)").
	WhereColumn("logins.user_id", "=", "users.id")

users := db.Table("users").OrderBySubDesc(lastLogin)
```

`WhereExists`匹配子查询至少返回一行的行，`WhereNotExists`匹配其他行。例如，此查询检索至少下了一个订单的每个用户：

```go
orders := db.Table("orders").WhereColumn("orders.user_id", "=", "users.id")

customers := db.Table("users").WhereExists(orders)
```

<a name="json-columns"></a>
### JSON 列

在列名中使用`->`可以读取 JSON 列，使用`[n]`可以读取数组元素。具有路径的列适用于`Where`、`WhereIn`、`WhereNull`、`Select`、`OrderBy`、`GroupBy`以及聚合：

```go
db.Table("users").WhereEq("options->language", "en")
db.Table("users").WhereEq("options->languages[0]", "en")
db.Table("users").WhereEq("options->notifications->mentions", true)
```

与文档保存的类型进行比较：数字表示 JSON 数字，字符串表示 JSON 字符串。在 SQLite 上，`WhereEq("options->size", "3")`与`{"size": 3}`不匹配。

您还可以查询 JSON 数组和对象键。 `WhereJSONContains`保留数组中包含值的行，或切片的每个值，`WhereJSONDoesntContain`保留其他行。 `WhereJSONContainsKey`保留文档具有键的行，即使是包含`null`的行，而`WhereJSONDoesntContainKey`保留其他行。 `WhereJSONLength`比较数组的长度：

```go
db.Table("users").WhereJSONContains("options->languages", "en")
db.Table("users").WhereJSONContains("options->languages", []string{"en", "de"})
db.Table("users").WhereJSONDoesntContainKey("options->theme")
db.Table("users").WhereJSONLength("options->languages", ">", 1)
```

当选定的 JSON 路径包含文本时，它会扫描到`string`。要将路径扫描到结构体字段中，请为其指定一个与该字段匹配的别名：

```go
type userLanguage struct {
	Name     string
	Language string
}
users, err := db.Table("users").Select("name", "options->language as language").Get[userLanguage](ctx)
```

<a name="dates"></a>
### 日期

您可以使用`WhereDate`、`WhereTime`、`WhereYear`、`WhereMonth`或`WhereDay`来比较日期和时间列的一部分。 `WhereDate`和`WhereTime`取文字或`time.Time`：

```go
db.Table("orders").WhereDate("created_at", "=", "2026-10-31")
db.Table("orders").WhereYear("created_at", "=", 2026)
```

这些子句将列包装在函数中，因此数据库无法对其使用索引。在大表上，将列与范围进行比较，例如`WhereBetween("created_at", start, end)`。

许多日期条件与当前时间进行比较：例如，逾期发票或今天下的订单。`WherePast`和`WhereFuture`将某一列与现在进行比较。`WhereToday`、`WhereBeforeToday`、`WhereAfterToday`将其日期与今天的日期进行比较：

```go
db.Table("invoices").WherePast("due_at").WhereNull("paid_at")
db.Table("orders").WhereToday("created_at")
db.Table("events").WhereAfterToday("starts_at")
```

要包含现在时，请使用`WhereNowOrPast`、`WhereNowOrFuture`、`WhereTodayOrBefore`或`WhereTodayOrAfter`。日期列中具有`NULL`值的行不符合这些条件。

当查询运行时，这些条件从上下文中读取 Laravel 的 UTC 时钟。当您需要特定用户所在时区的“今天”时，请改为查询该用户一天的开始和结束之间的范围：

```go
chicago, err := time.LoadLocation("America/Chicago")
if err != nil {
	return err
}

start := date.TodayIn(ctx, chicago).In(chicago)
end := start.AddDate(0, 0, 1)

db.Table("orders").WhereGe("created_at", start).WhereLt("created_at", end)
```

<a name="full-text-search"></a>
### 全文检索

`like`条件在大型文本列上会变慢并且无法对其匹配项进行排名。对于文章或帖子的搜索框，请改用全文搜索。 `db.FullText`描述了一种搜索，该搜索匹配其列包含搜索词作为单词而不是精确子字符串的行。它在 PostgreSQL、MySQL 和 MariaDB 上运行。使用`WhereFullText`进行搜索过滤不会对结果进行排序，因此如果您想首先找到最相关的匹配项，请将相同的搜索传递给`OrderByRelevance`：

```go
func Search(r *web.Request) *web.Response {
	var params struct {
		Q string `json:"q"`
	}
	if err := r.QueryInto(&params); err != nil {
		return web.Fail(err)
	}

	search := db.FullText{Columns: []string{"title", "body"}, Terms: params.Q}

	posts, err := db.Table("posts").
		WhereFullText(search).
		OrderByRelevance(search).
		Limit(10).
		Get[Post](r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts)
}
```

这些列需要精确地在搜索列上建立全文索引。在迁移中创建[`table.FullText`](schema.md#creating-indexes)，例如`table.FullText("title", "body")`。

你可以用`db.FullText`的`Mode`字段自定义数据库解析搜索词的方式，用`Language`字段设置PostgreSQL的文本搜索配置，除非你另外设置，否则就是`english`：

```go
search := db.FullText{
	Columns:  []string{"title", "body"},
	Terms:    `"query builder" -legacy`,
	Mode:     db.WebSearch,
	Language: "english",
}
```

| 模式 | 数据库 | 描述 |
| --- | --- | --- |
| `db.NaturalLanguage` | PostgreSQL、MySQL、MariaDB | 默认。 PostgreSQL 将行与每个单词匹配，而 MySQL 和 MariaDB 将行与其中任何单词匹配 |
| `db.WebSearch` | PostgreSQL | 搜索引擎语法：短语的引号，`or`和`-`排除单词 |
| `db.Phrase` | PostgreSQL | 将相邻的单词按顺序匹配 |
| `db.Boolean` | MySQL、玛丽亚数据库 | 布尔模式：必填词前`+`，排除词前`-`，前缀后`*` |
| `db.Expanded` | MySQL、玛丽亚数据库 | 使用最佳匹配的单词扩展搜索 |

使用另一个数据库模式的查询在运行时会失败。 PostgreSQL 对单词进行词干处理，因此“running”会找到“run”。 MySQL没有，所以在`db.Boolean`模式下搜索`run*`来匹配单词开头。

MySQL 和 MariaDB 无法搜索尚未提交的行，并且测试的行永远不会提交，因此插入其搜索的行的测试什么也找不到。将它们插入到以[`laraveltest.SeedOnce`](testing.md#seeding-the-database)运行测试的数据填充器中，其行已提交。

> [!WARNING]
> 对`taylor@example.com`或`C++`等普通输入使用`db.Boolean`模式，可能出现语法错误。此模式只应处理由应用代码构造的检索表达式。处理搜索框输入时，MySQL 使用默认模式，PostgreSQL 使用`db.WebSearch`。

<a name="vector-similarity"></a>
### 向量相似度

向量搜索通过含义而不是精确的单词匹配来查找行。存储每行的向量嵌入并查询最接近目标嵌入的行。向量查询在扩展名为[PG 向量](https://github.com/pgvector/pgvector)的 PostgreSQL 上以及 MariaDB 11.7 或更高版本上运行。用[`table.Vector`](schema.md#vector-columns)创建列。

使用[AI SDK](ai.md#querying-embeddings)，在插入或更新行时将纯文本扩展包在`db.Embed`中，Laravel 在运行查询之前自动生成嵌入：

```go
err := db.Table("documents").Insert(ctx, db.Values{
	"title":     "Napa Valley Guide",
	"embedding": db.Embed("Napa Valley has great wine."),
})
```

`WhereVectorSimilarTo(column, target, minSimilarity)`过滤与目标相似度至少为`minSimilarity`的行，首先对最接近的匹配进行排序。余弦相似度范围为 -1 到 1，其中指向相同方向的向量得分为 1，垂直向量得分为 0，相反向量得分为 -1。传递纯字符串会自动生成并缓存搜索嵌入：

```go
type Document struct {
	ID        int64     `json:"id"`
	Title     string    `json:"title"`
	Embedding db.Vector `json:"-"`
}

documents, err := db.Table("documents").
	WhereVectorSimilarTo("embedding", "best wineries in Napa Valley", 0.4).
	Limit(10).
	Get[Document](ctx)
```

如果你已经持有嵌入向量（例如从另一行读回的`db.Vector`、`ai.Embedding`或`[]float32`），请将其直接传递给`Insert`、`WhereVectorSimilarTo`或`OrderByVectorDistance`：

```go
embedding := db.Vector{0.12, -0.53, 0.88}

documents, err := db.Table("documents").
	WhereVectorSimilarTo("embedding", embedding, 0.4).
	Limit(10).
	Get[Document](ctx)
```

你搜索的嵌入必须具有与列一样多的维度。要查找最接近的行（无论它们有多相似），例如最接近搜索短语或读者正在查看的文档的五个文档，请使用带限制的`OrderByVectorDistance("embedding", document.Embedding)`（或传递纯字符串）。存储的向量扫描到`db.Vector`字段，你可以将其按原样传递给任一方法。要了解有关生成、缓存和查询嵌入的更多信息，请查看[AISDK 使用指南](ai.md#querying-embeddings)。

<a name="ordering-grouping-limit-and-offset"></a>
## 排序、分组、限制和偏移

`OrderBy`按列升序排序查询结果，`OrderByDesc`按降序排序。您可以链接多个调用来按多个列进行排序：

```go
db.Table("users").OrderByDesc("created_at").OrderBy("name")
```

`Latest()`和`Oldest()`按`created_at`排序，最新或最旧在前。你可以传递另一列，例如帖子的发布日期：

```go
db.Table("logins").Latest().Limit(10)
db.Table("posts").Oldest("published_at")
```

按不能为`NULL`的列排序，例如`created_at`，因为数据库对于`NULL`所在的位置不一致。

要按照你选择的顺序按值列表对行进行排序（例如，按照你的支持团队处理票证的顺序），请使用`InOrderOf`。其值不在列表中的行排在最后：

```go
db.Table("tickets").InOrderOf("status", "escalated", "open", "pending").OrderBy("id")
```

你可以使用`InRandomOrder`对行进行随机排序。要从重复使用的查询（例如共享提要查询）中删除排序，请调用`Reorder`，并在开始新排序后调用`OrderBy`：

```go
quote, err := db.Table("quotes").InRandomOrder().Value[string](ctx, "body")

newest := db.Table("posts").Latest()
byTitle := newest.Reorder().OrderBy("title")
```

如果要按照请求的方向排序（如`?direction=desc`），则用`db.ParseDirection`解析它并将其传递给`OrderByDirection`。在任何情况下它都接受`asc`和`desc`，其他任何情况都是错误并响应`400`：

```go
var params struct {
	Direction string `json:"direction"`
}
if err := r.QueryInto(&params); err != nil {
	return web.Fail(err)
}

direction, err := db.ParseDirection(cmp.Or(params.Direction, "asc"))
if err != nil {
	return web.Fail(err)
}

posts := db.Table("posts").OrderByDirection("title", direction)
```

`GroupBy`和`Having`方法对查询结果进行分组并过滤结果组。重复`Having`中的聚合表达式，而不是引用其别名，因为PostgreSQL不允许在`having`子句中使用列别名。 `OrHaving`与`or`连接条件，`HavingRaw`采用任何其他表达式：

```go
type authorCount struct {
	UserID int64
	Posts  int64
}
authors, err := db.Table("posts").
	Select("user_id").
	SelectRaw("count(*) as posts").
	GroupBy("user_id").
	Having("count(*)", ">", 10).
	Get[authorCount](ctx)
```

您可以使用`Limit`和`Offset`来限制返回的行数或跳过给定的行数。 `ForPage(page, perPage)`方法使用从 1 开始的页码同时设置两者：

```go
db.Table("users").OrderBy("id").ForPage(3, 15) // limit 15 offset 30
```

列出帖子的页面通常会显示每个帖子的最新评论。 `Limit(3)`总共会给您三个评论，因此添加`LimitPer("post_id")`来将限制应用于每个帖子的评论。当您通过模型关系加载评论时，带有限制的[约束预加载](model-relationships.md#constraining-eager-loads)会为您执行此操作：

```go
newest := db.Table("comments").
	WhereIn("post_id", postIDs).
	Latest().
	Limit(3).
	LimitPer("post_id")
```

要从请求中读取当前页面并自动生成分页链接，请使用`Paginate`。要了解更多信息，请查看[分页](pagination.md)指南。

如果你重复使用分页查询进行导出，请调用`WithoutLimit`取消行限制，调用`Offset(0)`从第一行开始。原始查询仍然返回请求的页面：

```go
page := db.Table("users").OrderBy("id").ForPage(3, 15)
allUsers := page.WithoutLimit().Offset(0)
```

<a name="conditional-clauses"></a>
## 条件子句

在搜索页面上，访问者可以填写过滤器的任意组合。`WhereContainsIf`和`WhereEqIf`仅当第一个参数为真时才应用它们的子句。

例如，传递[`validation.Sometimes`](validation.md#fields-a-request-may-leave-out)值的`Present`字段来区分`?votes=0`和缺失的过滤器。第一个查找没有投票的帖子，同时省略`votes`列出具有任意投票数的帖子：

```go
func Search(r *web.Request) *web.Response {
	var filters struct {
		Title string                    `json:"title"`
		Votes validation.Sometimes[int] `json:"votes"`
	}
	if err := r.QueryInto(&filters); err != nil {
		return web.Fail(err)
	}

	posts, err := db.Table("posts").
		WhereContainsIf(filters.Title != "", "title", filters.Title).
		WhereEqIf(filters.Votes.Present, "votes", filters.Votes.Value).
		Latest().
		Get[Post](r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts)
}
```

如果作者下拉列表对所有作者都使用`0`，则使用`WhereEqIf(authorID != 0, "user_id", authorID)`。要同时应用多个子句，请使用[`When`](models.md#scopes)。

当多个查询共享相同的约束时，将它们提取到接受并返回`*db.Query`的函数中，并应用`Scope`：

```go
func published(q *db.Query) *db.Query {
	return q.WhereEq("status", "published").WhereNotNull("published_at")
}

posts := db.Table("posts").Scope(published).Latest("published_at").Limit(10)
count, err := db.Table("posts").Scope(published).WhereEq("user_id", 42).Count(ctx)
```

<a name="joins"></a>
## 加入

你可以使用`Join`、`LeftJoin`和`RightJoin`将其他表连接到你的查询中。每个方法接受一个表名（可能有一个别名）和两列以与运算符进行比较。在连接查询中，用其表命名每一列（例如，`o.id`）并将左连接的列扫描到指针字段中，因为当没有行匹配时它们是`NULL`：

```go
type orderLine struct {
	ID       int64
	Email    string
	Refunded *int64
}
lines, err := db.Table("orders as o").
	Join("users as u", "u.id", "=", "o.user_id").
	LeftJoin("refunds as r", "r.order_id", "=", "o.id").
	Select("o.id", "u.email", "r.amount as refunded").
	Get[orderLine](ctx)
```

当加入需要多个条件时，例如仅匹配批准的退款，请使用`JoinOn`、`LeftJoinOn`或`RightJoinOn`。你传递的函数添加连接条件，其中`WhereColumn`用于列，其他`Where`方法用于值：

```go
refunds := db.Table("orders as o").
	LeftJoinOn("refunds as r", func(q *db.Query) *db.Query {
		return q.WhereColumn("r.order_id", "=", "o.id").WhereEq("r.status", "approved")
	}).
	Select("o.id", "r.amount as refunded")
```

对于没有连接条件的笛卡尔积，使用`CrossJoin`：

```go
variants := db.Table("sizes").CrossJoin("colors")
```

您还可以使用`JoinSub`或`LeftJoinSub`连接子查询，为其指定别名。例如，此查询将每个用户与其最近发布的时间戳连接起来：

```go
latest := db.Table("posts").
	Select("user_id").
	SelectRaw("max(created_at) as last_posted_at").
	GroupBy("user_id")

authors := db.Table("users").
	JoinSub(latest, "latest", "latest.user_id", "=", "users.id").
	Select("users.name", "latest.last_posted_at")
```

也可以给`db.TableSub`传递子查询和别名，直接从派生表中查询，例如查找总消费超过 1000 的顾客：

```go
totals := db.Table("orders").Select("user_id").SelectRaw("sum(total) as spent").GroupBy("user_id")

bigSpenders, err := db.TableSub(totals, "totals").WhereGt("spent", 1000).Pluck[int64](ctx, "user_id")
```

<a name="unions"></a>
## UNION 联合查询

您可以使用`Union`（删除重复行）或`UnionAll`（保留所有行）组合两个或多个查询的结果。查询必须选择相同数量的列。第一个查询的顺序、限制和偏移量适用于组合结果集，`Count`、`Exists`和[分页器](pagination.md)对组合行进行计数：

```go
noFirstName := db.Table("users").Select("id", "email").WhereNull("first_name")

type userEmail struct {
	ID    int64
	Email string
}
users, err := db.Table("users").
	Select("id", "email").
	WhereNull("last_name").
	Union(noFirstName).
	OrderBy("id").
	Get[userEmail](ctx)
```

<a name="raw-expressions"></a>
## 原始表达式

有时您可能需要插入查询生成器不直接建模的 SQL 表达式，例如窗口函数或自定义算术。原始方法将 SQL 嵌入查询中，并为每个`?`绑定一个值，就像[原始查询](database.md#binding-values)一样。绑定一个列表，用[`db.In`](database.md#binding-values)传递：

| 方法 | 添加 |
| --- | --- |
| `SelectRaw(sql, args...)` | 选定的列 |
| `WhereRaw(sql, args...)`, `OrWhereRaw(sql, args...)` | 括号内为条件 |
| `HavingRaw(sql, args...)` | 团体的条件 |
| `OrderByRaw(sql, args...)` | 一个排序 |

```go
multiplier, minimum := 1.5, 1000
seasons := []int{2025, 2026}

type rankedPlayer struct {
	Name     string
	Position int64
}
ranked, err := db.Table("players").
	Select("name").
	SelectRaw("rank() over (order by score desc) as position").
	WhereRaw("score * ? > ?", multiplier, minimum).
	WhereRaw("season in (?)", db.In(seasons)).
	OrderByRaw("score * ? desc", multiplier).
	Get[rankedPlayer](ctx)
```

要使用值所在的表达式（例如，投票数是反对票数两倍以上的帖子），请将其包含在`db.Raw`中。`db.Raw`充当`Where`中的值、插入或更新：

```go
db.Table("posts").WhereGt("votes", db.Raw("downvotes * ?", 2))
```

> [!WARNING]
> Laravel 在查询中逐字嵌入原始表达式的 SQL。将输入作为`?`的参数传递，并且永远不要根据用户输入构建 SQL 字符串。

<a name="inserts"></a>
## 插入记录

下面的写方法是通过`db.Table`直接对数据库表进行操作。如果您正在使用模型，请改用[`model.Create`](models.md#creating-models)，这样 Laravel 就会为您设置模型的时间戳。查询构建器不会设置时间戳列，例如`created_at`，因此请自行包含它们。

使用`Insert`和`db.Values`从列名映射到值以将新行插入表中：

```go
err := db.Table("users").Insert(ctx, db.Values{
	"name":  "Taylor",
	"email": "taylor@example.com",
	"votes": 0,
})
```

要在单个语句中插入多行，请传递多个指定相同列的`db.Values`。当行来自切片时，用`...`传递：

```go
emails := []string{"taylor@example.com", "abigail@example.com", "jess@example.com"}

rows := make([]db.Values, len(emails))
for i, email := range emails {
	rows[i] = db.Values{"email": email, "subscribed": true}
}

err := db.Table("subscribers").Insert(ctx, rows...)
```

由于每个值都作为绑定参数发送，因此非常大的批量插入可能会达到数据库的参数限制。对于大型导入，用`slices.Chunk(rows, 1000)`将行分割成块，并为每个块运行单独的`Insert`。

如果表有自增 ID，则使用`InsertGetID`插入一行并检索其生成的`id`，例如重定向到新行的页面。在 MySQL 和 MariaDB 上，`id`必须是表的自增列：

```go
func Store(r *web.Request) *web.Response {
	var form struct {
		Title string `json:"title"`
	}
	if err := r.BindInto(&form); err != nil {
		return web.Fail(err)
	}

	now := date.Now(r)

	id, err := db.Table("posts").InsertGetID(r, db.Values{
		"title":      form.Title,
		"created_at": now,
		"updated_at": now,
	})
	if err != nil {
		return web.Fail(err)
	}

	return web.RedirectRoute("posts.show", id)
}
```

在您的应用程序中，在插入之前[验证](validation.md)输入。

要静默跳过违反唯一索引的行，请使用`InsertOrIgnore`。它返回插入的行数：

```go
inserted, err := db.Table("users").InsertOrIgnore(ctx,
	db.Values{"id": 1, "email": "taylor@example.com"},
	db.Values{"id": 2, "email": "abigail@example.com"},
)
```

> [!WARNING]
> `InsertOrIgnore`还可能隐藏除重复之外的错误。例如，MySQL 和 MariaDB 可能会缩短对其列来说太长的字符串，并无论如何插入该行。当无效数据必须返回错误时使用`Insert`。

要直接从另一个查询的结果插入行，请使用`InsertUsing`。它以与子查询所选列相同的顺序填充您命名的列，并返回它插入的行数：

```go
inactive := db.Table("users").Select("id", "email").WhereEq("active", false)

archived, err := db.Table("archived_users").InsertUsing(ctx, []string{"user_id", "email"}, inactive)
```

<a name="upserts"></a>
### 更新插入

`Upsert`方法插入尚不存在的行并更新已存在的匹配行。上下文后面的第一个参数提供要插入的行，第二个参数列出标识现有记录的唯一列，第三个参数列出找到匹配行时要更新的列：

```go
_, err := db.Table("flights").Upsert(ctx,
	[]db.Values{
		{"departure": "Oakland", "destination": "San Diego", "price": 99},
		{"departure": "Chicago", "destination": "New York", "price": 150},
	},
	[]string{"departure", "destination"},
	[]string{"price"},
)
```

标识列必须具有唯一索引。传递`nil`作为最后一个参数来更新不属于其中之一的每一列。

当您需要从现有行计算更新值而不是直接替换它们时，请使用`UpsertSet`，它采用要设置的值而不是列列表，并使用`db.Excluded(column)`引用传入值。使用表名称限定现有列，以便 PostgreSQL 可以将它们与传入值区分开来。例如，当路径已存在时，此更新插入会增加页面的视图计数：

```go
_, err := db.Table("page_views").UpsertSet(ctx,
	[]db.Values{{"path": "/", "views": 1}},
	[]string{"path"},
	db.Values{"views": db.Raw("page_views.views + ?", db.Excluded("views"))},
)
```

<a name="updates"></a>
## 更新

使用`Update`和`db.Values`来修改与查询约束匹配的行。它返回匹配的行数，每个值可以是 Go 值、`db.Raw`表达式或[`validation.Sometimes`](validation.md#fields-a-request-may-leave-out)字段（存在时写入该值，不存在时省略该列）：

```go
_, err := db.Table("users").
	WhereEq("id", 1).
	Update(ctx, db.Values{"votes": db.Raw("votes + ?", 1), "name": "Taylor"})
```

为了更新计数器或余额等数字列，查询构建器提供`Increment`和`Decrement`。对于金钱和其他确切金额，请传递`numeric.Decimal`：

```go
_, err := db.Table("users").WhereEq("id", 1).Increment(ctx, "votes", 5)

_, err = db.Table("accounts").WhereEq("id", 42).Decrement(ctx, "balance", numeric.MustParse("25.00"))
```

要更新 JSON 列中的单个字段而不覆盖文档的其余部分，请在列键中使用`->`语法：

```go
_, err := db.Table("users").WhereEq("id", 1).Update(ctx, db.Values{"options->theme": "dark"})
```

表级更新和删除不能包含联接、组、排序或限制，如果包含，则返回错误。如果您需要使用这些子句来约束写入，请改为通过子查询（例如`WhereIn("id", db.Table(...))`）进行过滤。

<a name="update-or-insert"></a>
### 更新或插入

如果要更新现有记录或在不存在匹配记录的情况下插入该记录，请使用`UpdateOrInsert`。第一个`db.Values`参数定义用于定位现有行的属性，第二个参数提供要更新或插入的值：

```go
err := db.Table("users").UpdateOrInsert(ctx,
	db.Values{"email": "taylor@example.com"},
	db.Values{"name": "Taylor", "votes": 2},
)
```

因为`UpdateOrInsert`在写入之前检查是否有匹配的行，所以两个并发请求可能都会插入。当您需要原子冲突处理时，首选[`Upsert`](#upserts)。

<a name="updating-from-another-source"></a>
### 根据其他数据源更新

有时，每一行都需要不同的新值，并且这些值来自另一个表或查询。例如，一次处理一天退货的商店需要为每种产品的库存添加不同的数量。使用`UpdateFrom`可以更新一条语句中的每一个产品。向其传递值的源、将其行与表的行配对的函数以及要设置的值：

```go
returned := db.Table("returns as r").
	Select("product_id").
	SelectRaw("sum(quantity) as quantity").
	WhereNull("processed_at").
	GroupBy("product_id")

updated, err := db.Table("products").UpdateFrom(ctx, returned,
	func(q *db.Query) *db.Query {
		return q.WhereColumn("r.product_id", "=", "products.id")
	},
	db.Values{"stock": db.Raw("products.stock + r.quantity")},
)
```

源可能是一个查询，你可以在其表的名称或别名或表的名称下读取其行。没有匹配行的产品保留其库存。由于该语句读取两个源，因此请用其表限定你读取的每一列，如`products.stock`中。对于你更新的每一行，源最多应包含一行，因此当它可以包含更多行时，请先对其进行分组。模型查询也提供`UpdateFrom`，它设置模型的`updated_at`列。

如果新值已经在你的应用中，例如仓库扫描的计数，你可以将它们作为`db.Raw`源传递。在 PostgreSQL、`unnest`上将切片变成行：

```go
ids := []int64{1, 2, 3}
counts := []int64{40, 12, 0}

_, err := db.Table("products").UpdateFrom(ctx,
	db.Raw("unnest(?::bigint[], ?::bigint[]) as counted (id, stock)", ids, counts),
	func(q *db.Query) *db.Query {
		return q.WhereColumn("counted.id", "=", "products.id")
	},
	db.Values{"stock": db.Raw("counted.stock")},
)
```

<a name="deletes"></a>
## 删除

使用`Delete`删除与您的查询约束匹配的行。它返回已删除的行数。要从表中删除每一行并重置其自动增量计数器，请调用`Truncate`：

```go
_, err := db.Table("users").WhereLt("votes", 10).Delete(ctx)

err = db.Table("sessions").Truncate(ctx)
```

在 PostgreSQL 和 MySQL 上，`Truncate`在另一个表的外键引用的表上失败，因此用`Delete`来清空这样的表。

<a name="connections-and-transactions"></a>
## 连接与事务

除非上下文选择另一个配置的连接，否则查询将针对您的默认数据库连接运行。使用`db.Connection`获取一个上下文，其查询按名称在连接上运行：

```go
reporting := db.Connection(ctx, "reporting")

signups, err := db.Table("events").WhereEq("kind", "signup").Count(reporting)
```

在`db.Transaction`函数内，您使用函数上下文运行的每个查询都在事务中运行，因此所有语句都会一起提交或回滚：

```go
func Transfer(ctx context.Context, from, to, amount int64) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		_, err := db.Table("accounts").
			WhereEq("id", from).
			Decrement(ctx, "balance", amount)
		if err != nil {
			return err
		}

		_, err = db.Table("accounts").
			WhereEq("id", to).
			Increment(ctx, "balance", amount)
		if err != nil {
			return err
		}

		return db.Table("transfers").Insert(ctx, db.Values{
			"from_id": from,
			"to_id":   to,
			"amount":  amount,
		})
	})
}
```

当连接配置为[读写连接](database.md#read-and-write-connections)时，读取查询会自动使用副本。要强制特定查询从写入器读取，例如，在读取另一个请求最近写入的行时，传递`db.Writer(r)`作为其上下文：

```go
order, err := db.Table("orders").Find[Order](db.Writer(r), id)
```

<a name="pessimistic-locking"></a>
### 悲观锁

当两个并发请求读取和更新同一行（例如帐户余额）时，一个写入可能会默默地覆盖另一个。在事务内部，您可以使用`LockForUpdate`来防止竞争条件，它会阻止其他事务更改或锁定所选行，直到您的事务结束；或者使用`SharedLock`，它允许其他读取，同时防止更改：

```go
var ErrInsufficientFunds = errors.New("the account's balance is too low")

func Withdraw(ctx context.Context, id, amount int64) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		balance, err := db.Table("accounts").
			WhereEq("id", id).
			LockForUpdate().
			Value[int64](ctx, "balance")
		if err != nil {
			return err
		}
		if balance < amount {
			return ErrInsufficientFunds
		}

		_, err = db.Table("accounts").WhereEq("id", id).Decrement(ctx, "balance", amount)

		return err
	})
}
```

锁定查询总是针对写入者运行。 SQLite 不支持行级锁，因此这两种方法都不执行任何操作，但由于它一次只允许一个写入者，因此您可以使用[`db.TransactionWithAttempts`](database.md#handling-deadlocks)安全地重试有争议的事务。

<a name="skipping-or-failing-on-locked-rows"></a>
#### 遇到锁定行时跳过或报错

默认情况下，锁定查询会等待，直到释放冲突的锁。调用`SkipLocked`可以忽略被其他事务锁定的行，这在多个工作人员从共享表中获取任务时很有用，或者调用`NoWait`在行被锁定时立即失败。对于该错误，`db.FailureOf`返回`db.LockTimeout`。当查询没有自己的锁时，这两种方法都会锁定要更新的行。在 MySQL 上，这两种方法都需要 MySQL 8.0 或更高版本，而在 MariaDB 上，它们需要 MariaDB 10.6 或更高版本：

```go
id, err := db.Table("exports").
	WhereNull("started_at").
	OrderBy("id").
	SkipLocked().
	Value[int64](ctx, "id")
```

<a name="locking-specific-tables"></a>
#### 锁定指定表

当查询连接其他表时，锁会覆盖它读取的每个表的行。如果你只想更改其中之一，请使用该表的名称或别名调用`LockOnly`，这样其他事务仍可能锁定其余部分。例如，此查询锁定订单，但不锁定其客户。在 MySQL 上，`LockOnly`需要 MySQL 8.0 或更高版本，MariaDB 会锁定每个表的行，无论：

```go
status, err := db.Table("orders as o").
	Join("customers as c", "c.id", "=", "o.customer_id").
	WhereEq("o.id", 42).
	WhereEq("c.active", true).
	LockForUpdate().
	LockOnly("o").
	Value[string](ctx, "o.status")
```

<a name="non-key-updates"></a>
#### 非键值更新

在 PostgreSQL 上，`LockForUpdate`还使其他事务在插入外键引用锁定行的行之前等待，例如锁定客户的新订单。如果你不更改锁定行的键或删除该行，请使用`LockForNoKeyUpdate`让这些插入通过。MySQL 和 MariaDB 没有这样的锁，所以它的工作原理类似于`LockForUpdate`：

```go
credit, err := db.Table("customers").
	WhereEq("id", 7).
	LockForNoKeyUpdate().
	Value[int64](ctx, "credit")
```

<a name="debugging"></a>
## 调试

要检查查询将发送到数据库而不运行它的 SQL 和绑定值，请调用`ToSQL`：

```go
sql, args, err := db.Table("users").WhereGt("votes", 100).ToSQL(ctx)

// On PostgreSQL, sql is: select * from "users" where "votes" > $1
// and args is []any{100}.
```

要查看应用运行的每个查询，请将`LOG_LEVEL`设置为`debug`。要对每个查询进行操作，例如报告慢速查询，请注册[查询监听器](database.md#listening-for-queries)。
