# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: BSD-3-Clause
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

# -*- coding: utf-8 -*-
# !/usr/bin/python
"""
数据后处理相关的公共能力。

目前包含把测试结果写入 excel 报表的能力, 与具体业务(knet/dpdk 等)无关,
因此下沉到 base 层供各业务通道复用。
"""
import os
from datetime import datetime, timezone, timedelta

import openpyxl

from lib.dpu_logging import dpu_logging


class DataProcess:
    """数据处理工具集, 供各业务模块以静态方法方式调用"""

    @staticmethod
    def fill_excel(sheet_name, data_dict, excel_extension_name=None, excel_dir=None, jump_row=0):
        """
        把一条数据写入 excel 报表。

        说明: 首次写入某个 sheet 时由 field_name 生成表头, 之后每次调用追加一行;
        文件不存在时会在目标目录下新建 result_report_<后缀>.xlsx;
        目标目录不存在时会先自动创建。
        如果文件存在且有数据，会继续往后追加数据
        Args:
            sheet_name: sheet 页名称, 通常填测试场景名
            data_dict: 数据字典, 必须包含 field_name 作为表头, 其余键对应表头取值,
                例如 {'field_name': ["场景", "bs"], '场景': 'hotpot', 'bs': '4K'}
            excel_extension_name: excel 文件名后缀, 为空时使用当天日期(%Y%m%d)
            excel_dir: excel 文件夹路径, 为空时使用用户主目录; 目录不存在会自动创建
            jump_row: 为 1 时写入前空一行, 否则直接追加到末尾

        Returns:
            None

        Examples:
            from resources.DPU.base.data_process import DataProcess
            DataProcess.fill_excel(sheet_name="fio_result",
                                   data_dict={'field_name': ["场景", "bs"], '场景': 'hotpot', 'bs': '4K'},
                                   excel_dir="/home/testdata/")
        """
        data_header = data_dict.get("field_name")
        if data_header is None:
            raise ValueError("please add field_name data in data_dict")

        current_date_now = datetime.now(tz=timezone(timedelta(hours=8))).strftime("%Y%m%d")

        # 未指定目录时落到用户主目录
        excel_dir = os.path.expanduser("~") if not excel_dir else excel_dir
        excel_dir = os.path.expanduser(str(excel_dir))
        # 目录不存在时先创建, 避免保存报表时因目录缺失失败
        if not os.path.isdir(excel_dir):
            try:
                os.makedirs(excel_dir, exist_ok=True)
                dpu_logging.info(f"Excel dir {excel_dir} created successfully.")
            except OSError as e:
                dpu_logging.error(f"创建 excel 目录失败: {excel_dir}, {e}")
                raise

        if not excel_extension_name:
            excel_extension_name = current_date_now
        excel_file = os.path.join(excel_dir, f"result_report_{excel_extension_name}.xlsx")

        if not os.path.exists(excel_file):
            wb = openpyxl.Workbook()
            wb.save(excel_file)
            dpu_logging.info(f"Excel file {excel_file} created successfully.")
        else:
            dpu_logging.info(f"Excel file {excel_file} already exists.")

        # 打开Excel文件
        workbook = openpyxl.load_workbook(excel_file)
        # 创建Sheet页签
        if sheet_name not in workbook.sheetnames:
            # 创建名为'sheet_name'的Sheet页签
            sheet = workbook.create_sheet(sheet_name)
        else:
            sheet = workbook[sheet_name]
            # sheet已存在就对其进行修改

        # 获取第一行第一列的单元格
        cell = sheet.cell(row=1, column=1)

        # 判断单元格是否为空
        if cell.value is None:
            for j, header in enumerate(data_header, start=1):
                sheet.cell(row=1, column=j).value = header

        # 获取表头
        headers = [cell.value for cell in sheet[1]]
        # 获取数据
        data = []
        for header in headers:
            if header in data_dict:
                data.append(str(data_dict[header]))
            else:
                data.append("")

        if cell.value is not None:
            if jump_row == 1:
                # 空一行写入：找到最后有数据的行，然后空一行
                last_row = sheet.max_row
                while last_row > 1 and all(cell.value is None for cell in sheet[last_row]):
                    last_row -= 1

                target_row = last_row + 2
                # 在目标行写入数据
                for col_idx, value in enumerate(data, 1):
                    sheet.cell(row=target_row, column=col_idx).value = value
            else:
                # 不空行：直接追加到最后
                sheet.append(data)
        else:
            # 如果第一行是空的，直接在第一行写入数据（表头+数据）
            for col_idx, value in enumerate(data, 1):
                sheet.cell(row=1, column=col_idx).value = value

        # 保存Excel表格
        workbook.save(excel_file)
        workbook.close()
