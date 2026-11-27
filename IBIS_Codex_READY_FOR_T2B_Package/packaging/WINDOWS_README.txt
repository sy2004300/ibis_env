IBIS Automation Windows Test 0.6.0
===================================

运行方式
--------
1. 将整个 IBIS_Automation_Windows_0_6_0_Test 文件夹完整解压。
2. 双击 IBIS_Automation.exe。
3. 不需要安装 Python，也不要单独移动 EXE；_internal 是运行所需目录。

版本信息
--------
项目首页和“关于软件”会显示软件版本、Git Commit 与运行平台。
Windows EXE 与 Linux Python 显示相同 Git Commit 时，代表来自同一套源码。

项目与日志目录
--------------
默认 Workspace：%LOCALAPPDATA%\IBIS_Automation\workspace
项目数据：Workspace\projects\<project_id>\project.json
启动及异常日志：Workspace\logs\ibis_automation.log

软件不会要求 EXE 所在目录可写，也不会自动覆盖导入的 Excel。
如项目来自另一台电脑且 MSI/SPF/Model Root 已失效，请在“参数配置”页面重新指定路径，再点击“保存项目”。
内置 TB 模板默认使用软件资源；外部模板目录可在“高级设置”中覆盖。

内置资源
--------
软件内置只读 TB 模板与运行所需配置。
_internal\resources\inputs 中包含仓库提供的 synthetic Demo Config/MSI/SPF/Model 数据。
_internal\resources\golden 中包含冻结的 Case Golden，只用于测试比较。
这些 synthetic 数据仅用于软件自检，不代表真实项目数据。

命令行验收（PowerShell）
-----------------------
Start-Process .\IBIS_Automation.exe -ArgumentList '--check --check-report check.json' -Wait
检查生成的 check.json，其中 status 应为 PASS、mode 应为 HEADLESS。

0.6.0 图形化 TB 配置
--------------------
1. 模块计划分别配置 DRV 拓扑和 RCV 拓扑；BOTH 模式下两者独立。
2. DRV 支持单端、真差分、假差分；RCV 支持单端、差分。
3. 左侧模块树和模块计划表格可联动选择当前模块/方向。
4. 左下方显示对应图形模板，所有引脚使用中文角色名称并从图形外侧引出。
5. 支持编辑角色 Pin 到实际项目 Pin 的映射，并添加电阻/电容 Loading。
6. 图形化 Pin Mapping 和 Loading 会保存到项目配置，并随 Config Excel 导出/导入。

生成分支与兼容性
----------------
当前可执行生成流程保留原有兼容生成引擎；底层旧模板文件和调用接口继续保留。
自主 TB 模板分支已预留扩展入口，但本测试版尚未开放完整的自研模板包生成。
假差分 TX 当前用于图形化配置与拓扑表达，兼容生成分支不会将其错误地按真差分模板生成；选择假差分时会阻止兼容生成。
当前图形化 Pin Mapping/Loading 保存为独立配置，尚未接入兼容生成引擎的网表改写；后续由自主 TB 模板分支消费。

当前能力与边界
--------------
支持 Config 导入/导出、MSI/SPF/Model 检查、DRV/RCV 独立拓扑配置、图形化模板切换、角色 Pin 映射与 Loading 配置保存。
本软件不会运行真实 SPICE 仿真或 LSF；TB 文件生成仍按当前兼容分支能力执行。
