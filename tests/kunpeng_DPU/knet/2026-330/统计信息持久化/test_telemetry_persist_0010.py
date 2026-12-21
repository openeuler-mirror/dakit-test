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


class TestTelemetryPersist0010(BaseTestCase):
    """
    description:持久化功能硬盘空间不足的情况
    test_case_name: 持久化功能硬盘空间不足的情况
    test_case_number: telemetry_persist_0010
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.删除持久化文件，使用Dcat工具构造/etc/knet/run/stats/下磁盘空间满的错误，du查看磁盘空间，有预期结果E1
        S2.劫持启动redis，查看log，查看持久化路径下文件，有预期结果E2
        S3.删除持久化转储文件，在持久化文件存在的情况下，构造磁盘满错误，然后启动redis，有预期结果E3
        S4.劫持启动redis，在正常运行的时候构造磁盘满错误，有预期结果E4
    results:
        E1./etc/knet/run/stats/下磁盘空间已满
        E2.没有持久化文件被创建
        E3.没有持久化转储文件生成
        E4.持久化文件不再更新
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)


        self.persist_path = self.server_channel.persist_path
        self.persist_file = self.server_channel.persist_file
        self.persist_file_path = f"{self.persist_path}{self.persist_file}"

        self.server_channel.knet_send_cmd("uname -r")
        kernel = self.server_channel.knet_recv_output(pure_output=True)
        self.dcat_path = f"/home/images/{kernel}/dcat/dcat"

    def test_telemetry_persist_0010(self):
        self.info("S1.删除持久化文件，使用Dcat工具构造/etc/knet/run/stats/下磁盘空间满的错误，du查看磁盘空间，有预期结果E1")
        self.telemetry_channel.knet_send_cmd(f"\\rm -f {self.persist_file_path}")
        time.sleep(2)
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.dcat_path)
        self.assert_that(ret).is_equal_to(True)
        self.inject_full_disk()
        self.telemetry_channel.knet_send_cmd('df -h')

        self.info("E1./etc/knet/run/stats/下磁盘空间已满")
        ret = self.telemetry_channel.knet_recv_output()
        self.assert_that(ret).contains("100% /")

        self.info("S2.劫持启动redis，查看log，查看持久化路径下文件，有预期结果E2")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E2.没有持久化文件被创建")
        self.assert_that(ret).is_not_equal_to("")
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(False)

        self.server_channel.knet_channel_stop_process()
        time.sleep(2)
        self.clear_full_disk()

        # 重新启动生成persist.json文件
        self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(2)
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(True)
        self.server_channel.knet_channel_stop_process()

        self.info("S3.删除持久化转储文件，在持久化文件存在的情况下，构造磁盘满错误，然后启动redis，有预期结果E3")
        self.telemetry_channel.knet_send_cmd(f"\\rm -f {self.persist_path}knet_persist-*")
        time.sleep(2)
        ret = TelemetryPersist.get_persist_dump_files(self.telemetry_channel, self.persist_path)
        self.assert_that(ret).is_empty()
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(True)

        self.inject_full_disk()
        self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")

        self.info("E3.没有持久化转储文件生成")
        ret = TelemetryPersist.get_persist_dump_files(self.telemetry_channel, self.persist_path)
        self.assert_that(ret).is_empty()

        self.clear_full_disk()
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(0)

        self.info("S4.劫持启动redis，在正常运行的时候构造磁盘满错误，有预期结果E4")
        self.telemetry_channel.knet_send_cmd(f"\\rm -f {self.persist_file_path}")
        time.sleep(2)
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(False)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(2)
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(True)

        self.inject_full_disk()
        time.sleep(3)
        # 获取当前记录的时间
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            process_json = json_data.get(pstats, None)
            date1 = process_json["date"]
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid} {date1}")

        self.info("E4.持久化文件不再更新，log打印写文件失败")
        # 等待10秒
        time.sleep(10)
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            process_json = json_data.get(pstats, None)
            date2 = process_json["date"]
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid} {date2}")
            self.assert_that(date1).is_equal_to(date2)

    def inject_full_disk(self):
        self.telemetry_channel.knet_send_cmd(f'{self.dcat_path} "inject rfile_full (diskname) values (/)"')
        self.telemetry_channel.knet_recv_output()
        time.sleep(2)

    def clear_full_disk(self):
        self.telemetry_channel.knet_send_cmd(f'{self.dcat_path} "clean rfile_full where diskname=/"')
        self.telemetry_channel.knet_recv_output()
        time.sleep(2)

    def teardown_method(self):
        self.telemetry_channel.knet_channel_stop_process()
        self.clear_full_disk()
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
