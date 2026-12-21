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
from conftest import TelemetryPersist


class TestTelemetryPersist0005(BaseTestCase):
    """
    description:持久化功能文件权限测试
    test_case_name: 持久化功能文件权限测试
    test_case_number: telemetry_persist_0005
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持，删除目录/etc/knet/run/stats/
    steps:
        S1.普通用户cap启动knet进程1，查看/etc/knet/run/stats/目录，有预期结果E1
        S2.退出进程1，使用root启动knet进程2，查看持久化文件，有预期结果E2
        S3.查看/etc/knet/run/stats/目录，有预期结果E3
    results:
        E1.预期：文件权限为640，属组为cap，文件统计进程pid对的上
        E2.文件权限为640，属组为root，文件统计进程pid为进程2的pid
        E3.有转储的文件生成，权限为440，属组为cap，文件统计进程pid为进程1的pid
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持，删除目录/etc/knet/run/stats/")
        self.server, self.client = init_env

        self.info("单进程劫持，删除目录/etc/knet/run/stats/")

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.server_channel_cap = KnetChannel(self.server, user="cap")
        self.server_channel_cap2 = KnetChannel(self.server, user="cap")

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.persist_path = self.server_channel.persist_path
        self.persist_file = self.server_channel.persist_file
        self.persist_file_path = f"{self.persist_path}{self.persist_file}"
        self.server_channel.knet_send_cmd(f"rm -rf {self.persist_path}")
        self.server_channel.knet_send_cmd(f"sudo chown -R cap:cap /etc/knet/run/stats")
        time.sleep(2)
        self.server_channel_cap.knet_send_cmd("cd /etc/knet/run/stats")
        self.server_channel_cap.knet_recv_output()

    def test_telemetry_persist_0005(self):
        self.info("S1.普通用户cap启动knet进程1，查看/etc/knet/run/stats/目录，有预期结果E1")
        self.knet_comm_conf["dpdk"]["huge_dir"] = "--huge-dir=/home/cap/hugepages"
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel_cap.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(10)
        self.telemetry_channel.knet_send_cmd(f"ls -al {self.persist_file_path}")
        ret = self.telemetry_channel.knet_recv_output()
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        redis_pid = pids[0]

        self.info("E1.预期：文件权限为640，属组为cap，文件统计进程pid对的上")
        matches = re.search(f"([\w-]+)\.?\s+1\s+(\w+)\s+(\w+)\s+.*{self.persist_file_path}", ret)
        self.assert_that(matches).is_not_none()
        self.assert_that(matches.group(1)).is_equal_to("-rw-r-----")
        self.assert_that(matches.group(2)).is_equal_to("cap")
        self.assert_that(matches.group(3)).is_equal_to("cap")
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            self.assert_that(pid).is_equal_to(redis_pid)

        self.info("S2.退出进程1，使用root启动knet进程2，查看持久化文件，有预期结果E2")
        self.server_channel_cap.knet_channel_stop_process()
        time.sleep(2)

        self.server_channel.knet_send_cmd(f"sudo chown -R root:root /etc/knet/run/stats")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        self.telemetry_channel.knet_send_cmd(f"ls -al {self.persist_file_path}")
        ret = self.telemetry_channel.knet_recv_output()
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        redis_pid_root = pids[0]

        self.info("E2.文件权限为640，属组为root，文件统计进程pid为进程2的pid")
        matches = re.search(f"([\w-]+)\.?\s+1\s+(\w+)\s+(\w+)\s+.*{self.persist_file_path}", ret)
        self.assert_that(matches).is_not_none()
        self.assert_that(matches.group(1)).is_equal_to("-rw-r-----")
        self.assert_that(matches.group(2)).is_equal_to("root")
        self.assert_that(matches.group(3)).is_equal_to("root")
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            self.assert_that(pid).is_equal_to(redis_pid_root)

        self.info("S3.查看/etc/knet/run/stats/目录，有预期结果E3")
        self.telemetry_channel.knet_send_cmd(f"ls -al {self.persist_path}")
        ret = self.telemetry_channel.knet_recv_output()

        time.sleep(2)
        self.server_channel.knet_channel_stop_process()

        self.info("E3.有转储的文件生成，权限为440，属组为cap，文件统计进程pid为进程1的pid")
        dumpfile = TelemetryPersist.get_persist_dump_files(self.server_channel, self.persist_path)
        self.assert_that(len(dumpfile)).is_equal_to(1)
        matches = re.search(f"([\w-]+)\.?\s+1\s+(\w+)\s+(\w+)\s+.*{dumpfile[0]}", ret)
        self.assert_that(matches).is_not_none()
        self.assert_that(matches.group(1)).is_equal_to("-r--r-----")
        self.assert_that(matches.group(2)).is_equal_to("root")
        self.assert_that(matches.group(3)).is_equal_to("root")
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, dumpfile[0])
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            self.assert_that(pid).is_equal_to(redis_pid)

    def teardown_method(self):
        self.server_channel_cap.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd(f"sudo chown -R root:root /etc/knet/run/stats")
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel_cap2.knet_channel_close()
