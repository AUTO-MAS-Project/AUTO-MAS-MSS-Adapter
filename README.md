<!-- auto-mas:i18n
{"display_name_i18n":{"de_DE":"MSS-Adapter","sv_SE":"MSS-adapter","zh_TW":"MSS 專項","zh_CN":"MSS 专项","en":"MSS Adapter","ja":"MSS アダプター"},"description_i18n":{"de_DE":"Tägliche Aufgaben in Stella Sora mit MaaStellaSora ausführen.","sv_SE":"Kör dagliga uppgifter i Stella Sora med MaaStellaSora.","zh_TW":"用 MaaStellaSora 跑《星塔旅人》日常。","zh_CN":"用 MaaStellaSora 跑《星塔旅人》日常。","en":"Run Stella Sora dailies with MaaStellaSora.","ja":"MaaStellaSora で『ステラソラ』のデイリーを実行します。"},"tags_i18n":{"de_DE":["Stella Sora", "Skriptadapter"],"sv_SE":["Stella Sora", "Skriptadapter"],"zh_TW":["星塔旅人","腳本轉接"],"zh_CN":["星塔旅人","脚本适配"],"en":["Stella Sora","Script adapter"],"ja":["ステラソラ","スクリプト"]}}
-->

# AUTO-MAS MSS Adapter

MSS（MaaStellaSora / 星塔旅人）专项插件：MSS 托管、账号与 MSS 计划表。账号运行沿用宿主迁移分支上 MSS 自己的两层流程
（`manager.MSSManager` → `account_run.MSSAccountRun`），项目更新、运行池、agent 环境、worker 运行等交给 MFW 的三块积木插件
（`maafw_project_update`、`maafw_agent_env`、`maafw_runner`，只经它们的服务调，不 import 它们的模块），判定、记账、文案等
取专项共用库（`maafw_adapter_kit`）和两块解析库（`maafw_interface`、`maafw_native`）。

离线工具可以只导入 `mss_adapter.rules` 和 `mss_adapter.arrange`。读取插件声明时才加载宿主 SDK。

## 依赖与安装

- 使用已移除内置 MSS 的宿主，SDK 和共享包版本见 [pyproject.toml](pyproject.toml)。
- `requires` 通过专项共用库声明服务依赖，三个服务插件
  都要先启用。经服务调的都经 `services.SLOT`（插件启用时绑宿主给的解析器、停用时解，管理器、账号流程、钩子从槽里现取）。
- 提供服务：属主服务 `maafw.owner.mss_adapter.v1.<操作>` 由专项共用库的 `ConfigOwner` 和 `OwnerServiceMixin` 实现，
  宿主按插件生命周期登记和撤销属主服务。专项在启用失败、停用或退出时断开信号订阅。
- 项目就绪通知需要 `auto-mas-maafw-adapter-kit>=0.4.0,<0.5` 和 `auto-mas-maafw-project-update>=0.4.0,<0.5`。其余发行包版本范围见 `pyproject.toml`。
- 脚本类型键 `MSS`；只支持自动代理（`AUTO_PROXY`）；计划表类型 `MSSPlanConfig`；活动标识 `stellasora`。

本地联调：把本仓库目录联接到联调宿主树的 `plugins\mss_adapter`，宿主启动时发现并加载（做法见开工文档 §6）。

## 模块

| 模块 | 内容 | 来源（宿主迁移分支 `46785ce81`） |
| --- | --- | --- |
| `plugin.py` | 插件声明、属主登记、配置集合信号接线、停用预检 | 取代 `app/task/MSS/registration.py` |
| `hooks.py` | 按配置判定桌面分身能力 | 宿主原有配置判定 |
| `expander.py` | L3 外壳：整轮交给管理器 | 新写（开工文档 §2.5） |
| `owner.py` | 属主（新形 `ConfigOwner`，模块级 `OWNER`）、项目拒收原因 | `registration.py` 的属主部分 |
| `services.py` | 服务槽 `SLOT`、`requires`、经槽现取服务的客户端 | 新写（MFW 服务化） |
| `config.py` | `MSSConfig`、`MSSUserConfig`、`MSSPlanConfig` | `app/models/config/script.py`、`plan.py` 切片，换 SDK 基类 |
| `manager.py` | 脚本级管理器 | `app/task/MSS/manager.py` |
| `account_run.py` | 账号级流程 | `app/task/MSS/account_run.py` |
| `config_view.py` | 流程读写配置的唯一入口 | `app/task/MSS/config_view.py` |
| `arrange.py`、`rules.py` | 排队列、规则常量与项目判据 | 同名 |

## 托管配置与宿主声明

0.4.0 需要配套宿主提供 `auto-mas-core==5.10.0b2.dev2`。导入插件时会检查配置集合信号的复制来源。

| 入口 | 行为 |
| --- | --- |
| `MSSUserConfig.update()` | 保存任务快照前同步全局选项并加密密码字段。 |
| 账号新增、旧托管加载、项目就绪 | 按项目默认任务补齐空队列，保留用户手动编辑的队列。 |
| 外壳队列导入 | 读取保存后的账号快照，隐藏密码和旧密文，标记需要保留的全局输入。 |
| 托管集合 `add` | 复制托管时关闭目标的开发者模式，提交后从来源载荷建立目标视图并登记属主。 |
| 托管集合 `remove` | 提交后清理本托管的视图并核对运行池。 |
| 游戏字段定义与校验 | 所选控制器是 Adb 时只能绑模拟器，其余只能绑客户端；判断不了时不收窄 |
| `decl.execution_session_check` | 宿主可在线程中读取项目视图，仅允许选用 Win32 控制器的托管进入非主执行会话。 |
| `teardown_blockers` | 还有 MSS 托管在跑时拒绝停用、重载、卸载 |

外壳把管理器记下的「跳过」（项目正在切换 / 更新 / 被占用，或全员因停服维护跳过）和运行前检查没过的「异常」交给
L3 收尾，不再被覆盖成「完成」；管理器回调出错时也记「异常」。L2 显式传入托管 handle，管理器逐账号解析未选择、
`@parent` 或独立绑定，账号完整收尾后只释放本层申请的订阅。运行后更新等可选工作放在可取消的主流程，必要停止、保存与恢复归收尾。

## 跨插件调用（MFW 服务化）

源码里不 import 三块服务插件的任何模块（含函数体内）。经服务调的全部经 `services.SLOT` 现取：

- agent 环境：管理器的运行环境自检、运行池路由（`runtime_check`、`runtime_route`）。
- 项目：打开项目（共用库 `open_project` → `open_*`）、运行前 / 后更新（`update_*`）、运行环境确认（`confirm_*`）、收尾项目
  （`finish_*`）、队列预下载的发现（`discover_*`）、项目口径（`project_context`）、账号预约（`run_reserve`，交回经共用库
  `release_run_reservation` → `run_release`）、资源包修复（`repair_*`）、复制 / 删除托管（`script_cloned_*`、`script_removed_*`）。
  请求里的托管记录经本插件的属主 `owner.OWNER` 现读（共用库 `record_payload` 的字典形），导入报告也经它写回。
- 运行：账号句柄（`account_open` / `account_close`）、桌面游戏（`desktop_check` 在建计划的工作线程里同步调、`desktop_launch_*`、
  `desktop_quit_*`）、设备配置（`device_*`）、运行前设置（`pretask_*`、`pretask_rerun_check`、`pretask_kill_*`，停止后的退出确认
  `pretask_exit_watch_*` 由共用库的交回预约助手调）、跑计划（`plan_*`）。

## 已知问题

- 项目更新的 `update_start` 契约不收这一轮开始的时刻 `round_started_at`，运行前更新的会话请求里这一项是 0。项目更新只在收尾
  （`finish_*`，带着它）用这个时刻，行为不变；积木仓补上这个可选字段后，`manager._run_project_update` 要跟着传。
- 删除托管时，视图记着本属主、却是别的托管 id（视图目录名只取 uuid 前 12 位、撞上时共用）的情形不再单独认出来保留：项目服务的
  `script_removed` 只按属主判断，也不回记着的托管 id。

**宿主通知接口**：

- 通知任务基类和统计通知格式经 `auto_mas_core.host.core_notify_lifecycle`、`core_notify_formats_maafw` 取得，复用宿主原实现。

**行为上的简化**（开工文档 §5.2、§8）：

- 执行入口仍是「L3 外壳 + 沿用的管理器」，L3 的账号循环与 `can_run_user` 不用。
- 账号编辑器已接入 MAS 账号配置和原生项目两个恢复池。原生恢复在写入结束后才释放项目预约。
- 「仅更新」模式对插件类型不走插件路径。
- 托管与账号载荷从 `UserData` 变成 `users`，多了小写的 `info`；前端是否都读得到没有核实。
- 预下载：L2 把交付的路径写进任务参数 `prefetch_paths`，管理器组运行前更新（`update_*`）的请求时照旧从参数里取（读代码
  推断，没实跑）。
## 测试

在已安装依赖并能导入配套宿主的环境运行 `python -m pytest -q tests`。回归覆盖离线规则导入、面板挂载、托管信号、队列导入、配置恢复和取消收尾。

## 发布

由 AUTO-MAS-Project 的 `publish.yml` 使用 `pypi` 环境与同组织的 PyPI Trusted Publisher 完成；只有匹配包版本的发布标签会上传分发包。
