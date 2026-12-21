# DAkit_blue

鲲鹏DAkit 自动化测试框架与测试用例集。

DAkit 基于 Python 构建，提供统一的测试用例编写规范、公共能力封装以及可复用的测试用例资产，覆盖 DPDK 与 KNET 两大技术方向的网络特性自动化测试。

## 功能特性

- **统一的用例编写规范**：提供用例模板（`tests/test_case_template*.py`），通过 `@teststep` 标记测试步骤、`@condition` 初始化测试环境，保证用例结构与文本用例一一对应。
- **便捷的断言与日志**：内置 `AssertThat` 断言库（`lib/base.py`）与 `UtilApi` 日志/打印工具，支持彩色分级输出并同步落盘。
- **SSH 远程操作**：基于 paramiko 封装的 `SSHConnect`，支持命令执行、交互式登录、重启等待等操作。
- **DPDK 操作封装**：`DpdkChannel` / `Scapy` / `Nictool`，覆盖 testpmd 启停、流规则下发与查询、报文构造与发送、网卡配置与抓包等。
- **KNET 操作封装**：`KnetChannel` 与 `KnetTelemetryApi`，覆盖 KNET 协议栈配置、部署与遥测统计。
- **完整的用例资产**：`tests/kunpeng_DPU/` 按版本与特性组织 DPDK、KNET 相关用例。

## 目录结构

```text
DAkit_blue/
├── lib/                                  # 公共库
│   ├── base.py                           # 断言库 AssertThat、工具类 UtilApi、用例基类 KunpengTestCase
│   ├── testcase.py                       # teststep / condition 装饰器
│   └── dpu/
│       └── get_env.py                    # 测试环境信息（服务器 / 客户端 IP、密码、网卡属性）
├── resources/
│   └── DPU/                              # DPU 资源与操作封装
│       ├── base/
│       │   └── ssh.py                    # SSH 连接封装（paramiko）
│       └── system_fuc/
│           ├── knet/                     # KNET 协议栈
│           │   ├── knet_api.py           # KNET 操作 API
│           │   ├── knet_telemetry_api.py # KNET 遥测 API
│           │   ├── knet_deploy_open.py   # KNET 开源环境部署用例
│           │   └── knet_open_source_build.sh
│           └── dpdk/                     # DPDK
│               ├── dpdk_api.py           # DPDK 操作封装（DpdkChannel / Scapy / Nictool）
│               └── dpdk_deploy.sh
└── tests/                                # 测试用例
    ├── test_case_template.py             # 用例模板
    ├── test_case_template_detail.py      # 用例详细编写模板
    └── kunpeng_DPU/                      # 鲲鹏 DPU 用例集
        ├── DPDK/                         # DPDK 方向：hairpin、QinQ、qpool 等
        └── knet/                         # KNET 方向：按版本与特性目录组织（2025-330 ~ 2026-930）
```

## 运行环境与依赖

- Python 3.10+（建议 openEuler 22.03 及以上鲲鹏环境）
- paramiko（SSH 连接）
- loguru（日志记录）
- colorama（终端彩色输出）
- openpyxl（测试结果 / 遥测数据读写）

安装依赖：

```bash
pip install paramiko loguru colorama openpyxl
```

## 编写测试用例

参考 `tests/test_case_template.py` 与 `tests/test_case_template_detail.py`：

```python
from lib.testcase import teststep
from lib.base import KunpengTestCase

class DemoFunc0001(KunpengTestCase):
    """用例描述、编号、版本、前置条件、步骤、预期结果等元信息"""
    def setup(self, init_env):
        self.server, self.client = init_env

    @teststep()
    def step(self):
        ret = self.client.send_cmd("your_command")
        self.assert_that(ret).contains("expected")

    def teardown(self):
        pass
```

- `@teststep()`：标记测试步骤，用例方法名从 `step` / `step1`、`step2`... 连续编号。
- `@condition()`：标记环境初始化函数，使用生成器 `yield`，在用例结束后自动执行清理逻辑。
- 断言：使用 `self.assert_that(actual)`（来自 `lib/base.py` 的 `AssertThat`），支持 `is_equal_to`、`contains`、`is_true`、`is_between` 等链式断言。

## 用例覆盖范围

- **DPDK**：testpmd 流规则下发与查询、hairpin 自转发 / 配对转发、QinQ 双层 VLAN、qpool 队列池等。
- **KNET**：零拷贝、cothread、bond / 分叉、jumbo frame、多进程与可靠性、统计信息持久化、遥测（连接 / epoll / 流表 / 队列 / 带宽与包率 / 队列分配等）。

## License

本项目采用 [木兰宽松许可证，第2版（MulanPSL-2.0）](https://license.coscl.org.cn/MulanPSL2) 发布，详见 [LICENSE](LICENSE) 文件。

Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
