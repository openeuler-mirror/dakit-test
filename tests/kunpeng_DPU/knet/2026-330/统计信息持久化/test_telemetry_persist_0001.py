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
from conftest import TelemetryPersist


class TestTelemetryPersist0001(BaseTestCase):
    """
    description:持久化功能文件创建转储测试
    test_case_name: 持久化功能文件创建转储测试
    test_case_number: telemetry_persist_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.删除目录/etc/knet/run/stats/
    steps:
        S1.knet劫持启动redis，有预期结果E1
        S2.查看持久化路径下文件，有预期结果E2
        S3.使用jq命令解析文件，有预期结果E3
        S4.查看json内容，有预期结果E4
        S5.查看进程统计信息，有预期结果E5
        S6.一个一个判断各个stat里面的字段内容是否正确，根据资料里的，有预期结果E6
        S7.退出进程，重复步骤4,5，有预期结果E7
        S8.重新启动一个进程，有预期结果E8
        S9.检查转储的文件，有预期结果E9
        S10.重复步骤4,5检查这个转储文件，有预期结果E10
    results:
        E1.进程正常启动
        E2.有生成knet_persist.json
        E3.解析json字符串成功
        E4.有/ethdev/xstats/port0内容和redis进程Pid对应的统计信息，且只有一个进程
        E5.日期为最新的日期，有tcp_stat,conn_stat,pkt_stat,abn_stat,mem_stat,pbuf_stat这些子信息
        E6.字段内容均正确
        E7.字段内容均正确
        E8.有一个转储的文件
        E9.里面只记录了一个进程信息，且pid为第一次启动的进程pid
        E10.里面只记录了一个进程信息，且pid为第一次启动的进程pid
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.删除目录/etc/knet/run/stats/")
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
        self.server_channel.knet_send_cmd(f"rm -rf {self.persist_path}")

    def test_telemetry_persist_0001(self):
        self.info("S1.knet劫持启动redis，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E1.进程正常启动")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        redis_pid = pids[0]

        self.info("S2.查看持久化路径下文件，有预期结果E2")
        time.sleep(10)
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)

        self.info("E2.有生成knet_persist.json")
        self.assert_that(ret).is_equal_to(True)

        self.info("S3.使用jq命令解析文件，有预期结果E3")
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)

        self.info("E3.解析json字符串成功")
        self.assert_that(json_data).is_not_none()

        self.info("S4.查看json内容，有预期结果E4")
        xstats = json_data.get("/ethdev/xstats/port0", None)

        self.info("E4.有/ethdev/xstats/port0内容和redis进程Pid对应的统计信息，且只有一个进程")
        self.assert_that(xstats).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)

        self.info("S5.查看进程统计信息，有预期结果E5")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            self.assert_that(pid).is_equal_to(redis_pid)
            process_json = json_data.get(pstats, None)
            self.assert_that(process_json).is_not_none()
            self.info("E5.日期为最新的日期，有tcp_stat,conn_stat,pkt_stat,abn_stat,mem_stat,pbuf_stat这些子信息")
            ret = TelemetryPersist.check_date_is_familier(self.telemetry_channel, process_json["date"])
            self.assert_that(ret).is_equal_to(True)

            self.info("S6.一个一个判断各个stat里面的字段内容是否正确，根据资料里的，有预期结果E6")
            ret = knetTelemetryApi.check_stats_keys_exist_all(process_json)

            self.info("E6.字段内容均正确")
            self.assert_that(ret).is_equal_to(True)

        self.info("S7.退出进程，重复步骤4,5，有预期结果E7")
        # 退出前先获取一次最新数据
        json_data = None
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.server_channel.knet_channel_stop_process()
        time.sleep(5)

        self.info("E7.字段内容均正确")
        self.assert_that(json_data).is_not_none()
        xstats = json_data.get("/ethdev/xstats/port0", None)
        self.assert_that(xstats).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            cur_pid = pid  # 记录当前pid
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.assert_that(process_json).is_not_none()
            TelemetryPersist.check_date_is_familier(self.telemetry_channel, process_json["date"])
            self.assert_that(ret).is_equal_to(True)
            ret = knetTelemetryApi.check_stats_keys_exist_all(process_json)
            self.assert_that(ret).is_equal_to(True)

        self.info("S8.重新启动一个进程，有预期结果E8")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        dump_files = TelemetryPersist.get_persist_dump_files(self.telemetry_channel, self.persist_path)

        self.info("E8.有一个转储的文件")
        self.assert_that(len(dump_files)).is_equal_to(1)

        self.info("S9.检查转储的文件，有预期结果E9")
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, dump_files[0])

        self.info("E9.里面只记录了一个进程信息，且pid为第一次启动的进程pid")
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            self.assert_that(pid).is_equal_to(cur_pid)
            # 检查里面的字段
            process_json = json_data.get(pstats, None)
            self.assert_that(process_json).is_not_none()
            ret = knetTelemetryApi.check_stats_keys_exist_all(process_json)
            self.assert_that(ret).is_equal_to(True)

        self.info("S10.重复步骤4,5检查这个转储文件，有预期结果E10")
        # 退出当前进程，等待10秒后再次检查刚才的转储文件
        self.server_channel.knet_channel_stop_process()
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, dump_files[0])

        self.info("E10.里面只记录了一个进程信息，且pid为第一次启动的进程pid")
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            self.assert_that(pid).is_equal_to(cur_pid)

            # 检查里面的字段
            process_json = json_data.get(pstats, None)
            self.assert_that(process_json).is_not_none()
            ret = knetTelemetryApi.check_stats_keys_exist_all(process_json)
            self.assert_that(ret).is_equal_to(True)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
