# 升级流程

- [简介](#introduction)
- [升级原理](#how-upgrades-work)
- [执行升级](#running-an-upgrade)
- [为现有应用添加升级技能](#adding-the-upgrade-skill-to-an-existing-application)

<a name="introduction"></a>
## 简介

> [!WARNING]
> Laravel Rust 目前处于 Beta 阶段。1.0 之前的版本可能会对 API 和配置作出不兼容的更改。

Laravel Rust 应用的升级可以交给 AI 编程助手完成。每个版本的 `laravel-rust` 包都附带与该版本匹配的文档，包括逐版本的升级记录（`docs/upgrade.md`）。新建应用还包含 `upgrading-laravel-rust` [智能体技能](development.md#project-instructions-and-skills)，用于指导编程助手更新依赖、迁移代码并执行 Clippy 检查和测试。

<a name="how-upgrades-work"></a>
## 升级原理

升级过程需要以下两项配合：

- **随包提供的升级指南（`docs/upgrade.md`）。** 除了 `laravel-rust` 中的[版本配套文档](development.md#version-matched-framework-documentation)，每个版本还包含 `docs/upgrade.md`，按版本列出不兼容的 API 变更、需要搜索的代码、迁移前后的示例以及重要的默认值和行为变化。编程助手可以直接读取目标版本的准确说明，无需依赖训练数据或猜测。
- **`upgrading-laravel-rust` 技能。** 新建应用包含 `.agents/skills/upgrading-laravel-rust/SKILL.md`，它会指导编程助手完成从更新 `Cargo.toml` 和 `Cargo.lock` 到执行 Clippy 检查和测试的整个流程。

`docs/upgrade.md` 按版本记录变更，因此可以一次跨越多个版本。编程助手会从起始版本之后的第一版开始，按从旧到新的顺序逐版处理。

<a name="running-an-upgrade"></a>
## 执行升级

近期通过入门套件创建的应用已包含 `.agents/skills/upgrading-laravel-rust/SKILL.md`，并在 `AGENTS.md` 中列出了这项技能。要执行升级，请向编程助手发出以下指令：

```text
Upgrade Laravel to the latest version.
```

也可以指定目标版本，例如“将 Laravel 升级到 0.2.0”。编程助手会按技能说明执行以下步骤：

1. 记录当前已解析的`laravel-rust`版本。
2. 在 crates.io 上确认目标版本，更新 `Cargo.toml`（跨 `0.x` 次版本升级时保留已启用的 Cargo 特性），再运行 `cargo update -p laravel-rust`。
3. 找到新安装的 crate 的`docs/`目录，完整读取`docs/upgrade.md`。
4. 在应用中逐项排查当前版本至目标版本之间的不兼容变更，完成相关代码迁移，并更新本地 `.agents/skills/` 中受影响的示例。
5. 格式化、检查并测试你的应用（`cargo fmt`、`cargo clippy --all-targets`、`cargo test`和`cargo run -- route:list`），然后报告发生的更改以及值得在部署之前检查的任何行为或`.env`默认值。

<a name="adding-the-upgrade-skill-to-an-existing-application"></a>
## 为现有应用添加升级技能

如果创建应用时入门套件尚未提供 `upgrading-laravel-rust` 技能，请将以下提示词交给编程助手。它会安装技能、将其注册到 `AGENTS.md`，然后执行升级：

```text
Download https://raw.githubusercontent.com/laravel/rust/0.x/.agents/skills/upgrading-laravel-rust/SKILL.md into .agents/skills/upgrading-laravel-rust/SKILL.md, list `upgrading-laravel-rust` under the Skills section of AGENTS.md if it isn't already there, and then follow that skill to upgrade this application to the latest release of laravel-rust.
```

将 `.agents/skills/upgrading-laravel-rust/SKILL.md` 提交到仓库后，今后只需告诉编程助手升级 Laravel 即可。
