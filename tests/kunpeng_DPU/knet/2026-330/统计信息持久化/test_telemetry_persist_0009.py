# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
from resources.DPU.system_fuc.knet.knet_telemetry_api import knetTelemetryApi
import time
import re
import traceback
from conftest import TelemetryPersist


class TestTelemetryPersist0009(BaseTestCase):
    """
    description:持久化功能多进程下启动32个进程以及删除文件测试
    test_case_name: 持久化功能多进程下启动32个进程以及删除文件测试
    test_case_number: telemetry_persist_0009
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.配置队列数32个，顺序启动32个进程，有预期结果E1
        S2.jq查看持久化文件，有预期结果E2
        S3.再次尝试启动一个新进程，有预期结果E3
        S4.退出第1个进程，启动一个新的进程，查看持久化文件，有预期结果E4
        S5.退出第32个进程，启动一个新的进程，查看持久化文件，有预期结果E5
        S6.删除持久化文件，等待2秒，有预期结果E6
        S7.退出所有进程，启动一个新的进程，查看持久化文件，有预期结果E7
        S8.删除持久化文件，等待2秒，有预期结果E8
    results:
        E1.32个进程正常启动
        E2.里面有32个对应进程Pid的统计数据，持久化文件大小不超过2MB
        E3.启动失败
        E4.第1个进程的统计数据被新进程取代，其他进程保持不变
        E5.第32个进程的统计数据被新进程取代，其他进程保持不变
        E6.文件恢复，进程数据不变
        E7.最早的进程的数据被新进程取代，其他进程保持不变
        E8.文件恢复，只剩下最后启动的进程的数据
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.多进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)

        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 32
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-32"
        self.knet_comm_conf["dpdk"]["queue_num"] = 32
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.persist_path = self.server_channel.persist_path
        self.persist_file = self.server_channel.persist_file
        self.persist_file_path = f"{self.persist_path}{self.persist_file}"

    def test_telemetry_persist_0009(self):
        self.info("S1.配置队列数32个，顺序启动32个进程，有预期结果E1")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        for i in range(32):
            cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port {self.redis_port + i} --bind {self.redis_ip} &"
            self.server_channel.knet_send_cmd(cmd)
            time.sleep(3)
        self.server_channel.knet_recv_output()
        time.sleep(10)

        self.info("E1.32个进程正常启动")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(32)
        total_pids = pids

        self.info("S2.jq查看持久化文件，有预期结果E2")
        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(32)
        self.telemetry_channel.knet_send_cmd(f"ls -al {self.persist_file_path}")
        ret = self.telemetry_channel.knet_recv_output(pure_output=True)
        matches = re.search(f"([\w-]+)\.?\s+1\s+(\w+)\s+(\w+)\s+(\d+)\s.*{self.persist_file_path}", ret)
        self.assert_that(matches).is_not_none()
        size = int(matches.group(4))
        self.assert_that(size).is_less_than(2000001)

        self.info("E2.里面有32个对应进程Pid的统计数据，持久化文件大小不超过2MB")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)

        self.info("S3.再次尝试启动一个新进程，有预期结果E3")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 33, back=True)

        self.info("E3.启动失败")
        self.assert_that(ret).is_equal_to("")
        time.sleep(3)

        self.info("S4.退出第1个进程，启动一个新的进程，查看持久化文件，有预期结果E4")
        kill_pid = pids[0]
        total_pids.remove(kill_pid)
        self.telemetry_channel.knet_send_cmd(f"kill -3 {kill_pid}")
        time.sleep(5)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 34, back=True)
        time.sleep(5)
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(32)
        self.assert_that(pids).does_not_contain(kill_pid)
        total_pids.append(pids[31])

        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(32)

        self.info("E4.第1个进程的统计数据被新进程取代，其他进程保持不变")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)

        self.info("S5.退出第32个进程，启动一个新的进程，查看持久化文件，有预期结果E5")
        kill_pid = pids[30]  # 倒数第二个,因为第四步新起了一个进程
        total_pids.remove(kill_pid)
        self.telemetry_channel.knet_send_cmd(f"kill -3 {kill_pid}")
        time.sleep(5)
        self.server_channel.knet_send_cmd("\n")
        self.server_channel.knet_recv_output()
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 35, back=True)
        time.sleep(5)
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(32)
        self.assert_that(pids).does_not_contain(kill_pid)
        total_pids.append(pids[31])

        self.telemetry_channel.knet_send_cmd(f"jq . {self.persist_file_path} | grep -e '\"pid\"' -e '\"date\"'")
        self.telemetry_channel.knet_recv_output()
        time.sleep(5)
        self.telemetry_channel.knet_send_cmd(f"jq . {self.persist_file_path} | grep -e '\"pid\"' -e '\"date\"'")
        self.telemetry_channel.knet_recv_output()

        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(32)

        self.info("E5.第32个进程的统计数据被新进程取代，其他进程保持不变")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)

        self.info("S6.删除持久化文件，等待2秒，有预期结果E6")
        self.telemetry_channel.knet_send_cmd(f"\\rm -f {self.persist_file_path}")
        time.sleep(10)
        self.telemetry_channel.knet_send_cmd("jq . /etc/knet/run/stats/knet-persist.json | grep pid")
        self.telemetry_channel.knet_recv_output()

        self.info("E6.文件恢复，进程数据不变")
        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(32)
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)
        self.total_pids = total_pids

        total_pids = self.total_pids
        self.info("S7.退出所有进程，启动一个新的进程，查看持久化文件，有预期结果E7")
        self.telemetry_channel.knet_send_cmd(f"kill {total_pids[1]}")   # 挑一个进程先删除
        time.sleep(5)
        self.server_channel.knet_send_cmd("\n")
        self.server_channel.knet_recv_output()
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(31)
        for pid in pids:
            self.telemetry_channel.knet_send_cmd(f"kill -3 {pid}")
            time.sleep(1)
        time.sleep(5)
        self.server_channel.knet_send_cmd("\n")
        self.server_channel.knet_recv_output()
        time.sleep(3)

        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(0)

        # 获取到最久没更新的进程，这个进程会被替换
        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(32)
        last_date = ""
        last_pid = -1
        isFirst = True
        for pid, pstats in pid_mapping:
            process_json = json_data.get(pstats, None)
            cur_date = process_json["date"]
            cur_pid = process_json["pid"]
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {cur_pid} {cur_date}")
            if isFirst:
                last_pid = cur_pid
                last_date = cur_date
                isFirst = False
                continue
            ret = TelemetryPersist.get_date_interval(last_date, cur_date)
            self.server_channel.knet_print(f"时间差 {ret}")
            if ret <= 0:
                # 获取到时间最小的pid
                last_pid = cur_pid
                last_date = cur_date
        self.server_channel.knet_print(f"获取到最晚更新进程 {last_pid}: {last_date}")

        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 36, back=True)
        time.sleep(5)
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)

        total_pids.remove(last_pid)
        total_pids.append(pids[0])

        self.telemetry_channel.knet_send_cmd("ps -ef | grep redis-server")
        self.telemetry_channel.knet_recv_output()
        self.telemetry_channel.knet_send_cmd(f"jq . {self.persist_file_path} | grep -e '\"pid\"' -e '\"date\"'")
        self.telemetry_channel.knet_recv_output()
        time.sleep(10)
        # 等待持久化文件重建, 先获取一次, 不然概率会不刷新pid
        self.telemetry_channel.knet_send_cmd(f"jq . {self.persist_file_path} | grep -e '\"pid\"' -e '\"date\"'")
        self.telemetry_channel.knet_recv_output()
        json_data, pid_mapping = self.get_pid_mapping()
        time.sleep(3)

        self.info("E7.最早的进程的数据被新进程取代，其他进程保持不变")
        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(32)
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"插入进程后映射关系 {pstats}: {pid}")
        for pid, pstats in pid_mapping:
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)

        self.info("S8.删除持久化文件，等待2秒，有预期结果E8")
        self.telemetry_channel.knet_send_cmd(f"\\rm -f {self.persist_file_path}")

        # 等待持久化文件重建, 先获取一次, 不然概率会不刷新pid
        time.sleep(10)
        self.telemetry_channel.knet_send_cmd(f"jq . {self.persist_file_path} | grep -e '\"pid\"' -e '\"date\"'")
        self.telemetry_channel.knet_recv_output()
        json_data, pid_mapping = self.get_pid_mapping()
        time.sleep(5)
        self.telemetry_channel.knet_send_cmd(f"jq . {self.persist_file_path} | grep -e '\"pid\"' -e '\"date\"'")
        self.telemetry_channel.knet_recv_output()

        self.info("E8.文件恢复，只剩下最后启动的进程的数据")
        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, pids)

    def get_pid_mapping(self):
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        return json_data, pid_mapping

    def check_process_json(self, process_json, pid, pids):
        if pid not in pids:
            KnetChannel.knet_print("-----------------------------------------------------")
            stack = traceback.extract_stack()
            for frame in stack[-5:]:
                KnetChannel.knet_print(f"{frame.filename}:{frame.lineno} in {frame.name}")
                KnetChannel.knet_print(f"  {frame.line}")
            KnetChannel.knet_print("-----------------------------------------------------")
            for i in range(3):
                KnetChannel.knet_print("-----------------------------------------------------")
                self.telemetry_channel.knet_send_cmd(f"jq . {self.persist_file_path} | grep pid")
                self.telemetry_channel.knet_recv_output()
                KnetChannel.knet_print("-----------------------------------------------------")
                time.sleep(10)
        self.assert_that(pids).contains(pid)
        self.assert_that(process_json).is_not_none()
        ret = knetTelemetryApi.check_stats_keys_exist_all(process_json)
        self.assert_that(ret).is_equal_to(True)

    def teardown_method(self):
        self.telemetry_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_send_cmd("pkill redis")
        time.sleep(5)
        self.telemetry_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(3)
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
