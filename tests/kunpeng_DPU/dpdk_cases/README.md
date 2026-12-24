# DPDK 用例（knet 风格）

本目录由 `tests/kunpeng_DPU/dpdk_1823` 迁移而来：一条旧用例对应一个 `test_*.py`，
统一使用 `pytest + lib.base.BaseTestCase`，通过 `resources/DPU/system_fuc/dpdk/dpdk_api.py`
提供的统一 API 与被测机交互。

## 目录结构

```text
tests/kunpeng_DPU/dpdk_cases/
├── conftest.py            # 全目录共用 init_env 夹具（server/client 通道）
├── basic_stats/           # Basic 统计
├── checksum_offload/      # checksum 卸载（含 VxLAN / 非隧道 / 内交换 / vxlan cs）
├── fdir_rule/             # 报文规则（FDIR）配置
├── jumbo_frame/           # jumbo 帧
├── link_manage/           # link 状态管理（含 FEC）
├── mac_config/            # MAC 地址配置
├── mtu_config/            # MTU 配置
├── multi_process/         # 多进程
├── ol_flag/               # 查询标志位与 ol_flag
├── packet_forward/        # 收发包
├── promisc/               # 混杂模式（RX / TX / 内核态）
├── queue_manage/          # 队列管理
├── rss/                   # RSS（VxLAN / 单纯报文）
├── tso_offload/           # TSO 卸载（VxLAN / 基础功能）
├── vlan_offload/          # VLAN 卸载
├── bifur_bond/            # 流分叉：bond 场景
├── bifur_checksum/        # 流分叉：checksum
├── bifur_flow/            # 流分叉：流表管理
├── bifur_link/            # 流分叉：状态同步
├── bifur_queue/           # 流分叉：队列管理
├── bifur_reliable/        # 流分叉：可靠性
├── bifur_restrict/        # 流分叉：受限配置
├── bifur_rx/              # 流分叉：流量分叉功能
├── bifur_spec/            # 流分叉：规格
├── bifur_switch/          # 流分叉：开关验证
└── bifur_tx/              # 流分叉：TX 方向
```

## 命名规则

| 项 | 规则 | 示例 |
| --- | --- | --- |
| 文件 | `test_<CASE_ID>.py`（`test_` 小写，CASE_ID 保持旧编号大写） | `test_DPDK_LLT_PF_FDIR_FUNC_010.py` |
| 类 | `Test` + case_id 驼峰 | `TestDpdkLltPfFdirFunc010` |
| 方法 | `test_<CASE_ID>` | `test_DPDK_LLT_PF_FDIR_FUNC_010` |

`CASE_ID` 为旧用例文件名原样（大写），便于与旧目录一一对应追溯。

## 夹具与通道

`conftest.py` 提供 session 级 `init_env`，固定解包顺序：

```python
self.server, self.client, self.ssh_host, self.ssh_client = init_env
```

| 对象 | 用途 |
| --- | --- |
| `self.server_channel` | DUT 通道：testpmd、hinicadm3、绑定/解绑、dmesg |
| `self.client_channel` | 对端通道：scapy、tcpdump、tshark |
| `self.server_channel1` / `self.client_channel1` | 同一主机上的第二条通道，避免命令收发互相打断 |
| `self.ssh_host` / `self.ssh_client` | 携带 `pf_*` / `port_*` 环境属性 |

环境属性（`pf_name`、`pf_pci_num`、`port_name` 等）由平台注入的 `env.attr` 提供，
用例中不写死地址、口令与 MAC。

## 统一 API

所有用例只依赖 `resources/DPU/system_fuc/dpdk/dpdk_api.py`：

- `DpdkChannel`：`testpmd_*`、`flow_*`、`dev_up/dev_down`、`get_mac`、`dmesg_check`、
  `change_pci_to_igb/change_pci_to_hinic` 等。
- `Scapy`：报文头构造、`set_modifier`、`constrct_complete_packet`、`send_packets`、
  `run_scapy/exit_scapy`。
- `Nictool`：`ifconfig`、`tcpdump/tshark`、`hinicadm3_*`、`ethtool_*`、
  `set_trust`、计数器与 pcap 解析。

旧框架方法返回 `(retcode, retstr)`；统一 API 保持该约定（`testpmd_show_port` 例外，
带 `pattern` 时直接返回数值）。没有对应封装时，用
`self.server_channel.dpdk_send_recv("<原始命令>")` 下发，不臆造 API。

## 运行

必须在仓库根目录执行（否则 `from lib.base import ...` 会失败）：

```bash
# 单条用例
python -m pytest "tests/kunpeng_DPU/dpdk_cases/rss/test_DPDK_LLT_PF_RSS_VXLAN_010.py" -s -v

# 单个特性
python -m pytest "tests/kunpeng_DPU/dpdk_cases/bifur_rx" -s -v

# 只做收集（不连环境时用于静态检查）
python -m pytest "tests/kunpeng_DPU/dpdk_cases" --collect-only -q
```

环境参数由 `test_suit_info.json` 与平台注入；换环境时同步修改该文件。
