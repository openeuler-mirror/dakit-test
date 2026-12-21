# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

# -*- coding: utf-8 -*-
# !/usr/bin/python

class EnvInfo:
    def __init__(self):
        self.author = ''
        self.env_name = ''
        self.env_id = ''
        self.info = None  # 要调用的环境信息
        self.attr = None
        self.cmc = None
        self.policy_id_reliability = None
        self.fault_operate_policy = None
        self.get_env_info()

    def get_env_info(self):
        """
        获取环境信息
        """
        self.info = {}
        self.info['server']['ip'] = "xxx"
        self.info['server']["password"] = "xxx"
        self.info['server']['ip'] = "xxx"
        self.info['server']["password"] = "xxx"

env = EnvInfo()
