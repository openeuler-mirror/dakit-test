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
import time
import paramiko
from binascii import b2a_hex
from lib.dpu_logging import dpu_logging


class SSHConnect:
    """
    SSH 主机连接与交互式通道的公共能力。

    本类同时作为 DPU 各业务通道(KnetChannel/DpdkChannel 等)的基类:
        - 主机级操作: execute_cmd / run_cmd / send_cmd / reboot / close 等
        - 通道级操作: channel_login / channel_send_cmd / channel_recv_output 等

    通道级方法不关心通道由谁创建, 业务通道把自己的通道传进来即可, 无需重复实现;
    日志统一走 lib.dpu_logging。
    """

    def __init__(self, host, passwd, user='root', auto_connect=True):
        """
        初始化 SSH 连接, 默认在构造时立即建连。
        Args:
            host: 要执行命令的测试机 IP
            passwd: 登录密码
            user: 登录用户, 默认 root
            auto_connect: 是否在构造时立即建连。业务通道复用外部已有连接时传 False,
                避免子类调用父类构造时重复建立 SSH 连接
        Returns:
            None
        """
        self.host = host
        self.passwd = passwd
        self.user = user
        self.ssh = paramiko.SSHClient()
        # 本对象持有的交互式通道, 业务通道可以直接使用, 也可以把自己持有的通道传进来
        self.channel = None
        if auto_connect:
            self.connect()
        self.invoke_client = None

    def info(self, msg):
        """
        输出普通日志, 自动带上主机前缀。
        Args:
            msg: 日志内容
        Returns:
            None
        """
        dpu_logging.info("[%s] %s" % (self.host, msg))

    def error(self, msg):
        """
        输出错误日志, 自动带上主机前缀。
        Args:
            msg: 日志内容
        Returns:
            None
        """
        dpu_logging.error("[%s] %s" % (self.host, msg))

    def connect(self, times=5, interval=10):
        """
        建立 SSH 连接, 失败时按重试次数与间隔重连。
        Args:
            times: 最大尝试次数
            interval: 每次失败后的等待时间(s)
        Returns:
            None
        """
        self.ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        connect_times = 0
        while connect_times < times:
            try:
                self.ssh.connect(hostname=self.host, port=22, username=self.user, password=self.passwd, timeout=1000)
                break
            except Exception as e:
                if connect_times == (times - 1):
                    self.error('login failed')
                    raise e
            connect_times += 1
            time.sleep(interval)
        self.info(f'login success: {self.user}@{self.host} {self.passwd}')

    def reboot(self, times=5, interval=10):
        """
        重启测试机并等待其断开, 之后自动重连。
        Args:
            times: 等待掉电的最大轮数
            interval: 每轮等待时间(s)
        Returns:
            None
        """
        self.info('reboot')
        self.execute_cmd("reboot")

        self.info('Waiting for server disconnect')
        connect_times = 0
        while connect_times < times:
            time.sleep(interval)
            try:
                self.ssh.connect(hostname=self.host, port=22, username=self.user, password=self.passwd, timeout=200)
                if connect_times == (times - 1):
                    self.error('the server has not been disconnected')
            except Exception as e:
                if connect_times == (times - 1):
                    self.error('login failed')
                    raise e
                break
            connect_times += 1

        self.info('Reconnecting to the Server')
        self.connect(times=60, interval=10)

    def execute_cmd(self, cmd, timeout=300):
        """
        在物理机上执行 linux 命令。
        Args:
            cmd: 要执行的 linux 命令
            timeout: 命令执行超时时间(s), 小于等于 0 表示不设超时
        Returns:
            (状态码, 标准输出, 标准错误) 三元组; 状态码 0 表示命令执行成功
        """
        self.info("[ execute_cmd ] %s" % cmd)
        if timeout > 0:
            stdin, stdout, stderr = self.ssh.exec_command(cmd, timeout=timeout)
        else:
            stdin, stdout, stderr = self.ssh.exec_command(cmd)
        statu = stdout.channel.recv_exit_status()
        ret_out = stdout.read().decode(encoding="utf-8")
        ret_err = stderr.read().decode(encoding="utf-8")
        self.info("[%s] : %s" % (self.host, ret_out + ret_err))
        return statu, ret_out, ret_err

    def close(self):
        """
        关闭 SSH 连接。
        Args:
            None
        Returns:
            None
        """
        # 关闭ssh连接
        self.ssh.close()

    def send_file_to_host(self, local_file, remote_file):
        """
        从执行机传输文件到测试机, 文件已存在时直接覆盖。
        Args:
            local_file: 执行机上的文件路径, 需具体到文件名
            remote_file: 测试机上的文件路径, 需具体到文件名
        Returns:
            None
        """
        trans = paramiko.Transport((self.host, 22))
        trans.connect(username=self.user, password=self.passwd)
        sftp = paramiko.SFTPClient.from_transport(trans)
        sftp.put(localpath=local_file, remotepath=remote_file)

    def invoke_shell_login(self, cmd, password):
        """
        打开 ssh 交互式通道并完成远程登录(含 yes/no 与密码交互)。
        Args:
            cmd: 登录命令
            password: 登录密码
        Returns:
            channel: 登录完成的交互式通道对象
        """
        try:
            channel = self.ssh.invoke_shell()
            channel.keep_this = self.ssh
            channel.settimeout(60)
            channel.send(cmd + "\n")

            results = ''
            while 1:
                time.sleep(1)
                res = channel.recv(65535).decode('utf-8')
                if res.endswith('# ') or res.endswith('#') or res.endswith('$ ') or res.endswith('$ '):
                    return channel
                results += res
                if "yes/no" in results:
                    channel.send("yes" + "\n")
                if "password" in results:
                    channel.send(password + "\n")
                    return channel
                if "Password" in results:
                    channel.send(password + "\n")
                    return channel
        except Exception as e:
            dpu_logging.failed(e)
            raise e

    def channel_login(self, owner, user="root", host="", password="", is_vm=False):
        """
        在指定连接对象上创建交互式通道, 并记录通道所属主机。
        注意这里是通道由谁创建而不是谁来调用: 业务通道(KnetChannel)继承 SSHConnect 后,
        self 本身就是业务通道, 真正的连接对象在 self.ssh 上, 所以必须显式传入 owner。
        Args:
            owner: 持有连接的对象, 通常是 self(SSHConnect) 或 self.ssh(KnetChannel)
            user: 登录用户, root 直接在已有 ssh 连接上开通道
            host: 通道所属主机 ip, 为空时取 owner.host
            password: 非 root 或虚机登录时使用的密码
            is_vm: 是否为虚机通道
        Returns:
            channel: 交互式通道
        """
        if host == "":
            host = owner.host
        cmd = ""
        # 非root用户或虚机用户需要在通道里再登录一次
        if user != "root" or is_vm:
            cmd = f"ssh {user}@{host}"
        channel = owner.invoke_shell_login(cmd, password)
        channel._my_host = host
        return channel

    def delete_channel(self, channel):
        """
        关闭交互式通道。
        Args:
            channel: 通道对象, 为空时直接返回
        Returns:
            None
        """
        if channel is None:
            return
        try:
            channel.close()
        except Exception as e:
            dpu_logging.error(f"close channel failed: {e}")
        return

    def channel_send_cmd(self, channel, cmd, time_out=60):
        """
        在交互式通道上发送一条命令(只发不收)。
        Args:
            channel: 通道对象
            cmd: 要执行的命令
            time_out: 发送后接收的超时时间(s)
        Returns:
            None
        """
        dpu_logging.info(f"[{getattr(channel, '_my_host', self.host)}] [cmd ] : {cmd}")
        # 先把上一次命令可能的打印缓冲区清理一下
        time.sleep(0.2)
        if channel.recv_ready():
            buff = channel.recv(65535)
        channel.settimeout(time_out)
        if not cmd.endswith('\n'):
            cmd = cmd + '\n'
        channel.send(cmd)
        return

    def channel_recv_output(self, channel, special_end=None, wait_time=5, print_output=True,
                            pure_output=False, interval=1):
        """
        接收交互式通道的命令输出, 直到命中提示符或超时。
        Args:
            channel: 通道对象
            special_end: 指定串尾, 收到即返回; 为空时按内置提示符规则判断
            wait_time: 最大等待轮数
            print_output: 是否打印输出
            pure_output: 是否只返回去掉首尾提示行的纯输出
            interval: 每轮等待间隔(s), 各业务原先取值不同, 由调用方指定
        Returns:
            str: 命令输出
        """
        i = 0
        if special_end:
            special_end = special_end.encode("utf-8")
        time.sleep(0.2)
        buff = "".encode("utf-8")
        if channel.recv_ready():
            buff = channel.recv(65535)
        while not (self.get_end_str(buff, special_end)):
            time.sleep(interval)
            if channel.recv_ready():
                try:
                    seff = channel.recv(65535)
                    buff += seff
                except Exception as e:
                    dpu_logging.error("Recv channel data failed!")
                    break
            i += 1
            if i >= wait_time:
                dpu_logging.info("channel_recv timeout, exiting...")
                break
        try:
            result = buff.decode("utf-8", errors='ignore').replace("\r\r\n", "\r\n").replace("[m[K", "").replace(
                "[01;31m[K", "").replace("[K", "")
        except UnicodeDecodeError as e:
            result = buff.decode("utf8", errors='ignore').replace("\r\r\n", "\r\n").replace("[m[K", "").replace(
                "[01;31m[K", "")

        result = result.replace("\x1b[?2004l\r", "").replace("\r\n", "\n")

        # 做好回退转义后再输出
        result = self.remove_backspaces(result)
        if pure_output:
            result = self.channel_get__pure_output(result)

        if print_output:
            dpu_logging.info(f"[{getattr(channel, '_my_host', self.host)}] [recv] : {result}")
        return result

    def channel_send_recv(self, channel, cmd, time_out=60, special_end=None, wait_time=5,
                          print_output=True, pure_output=False, interval=1):
        """
        在交互式通道上执行一条命令并返回其输出。
        Args:
            channel: 通道对象
            cmd: 要执行的命令
            time_out: 发送后接收的超时时间(s)
            special_end: 指定串尾, 收到即返回
            wait_time: 最大等待轮数
            print_output: 是否打印输出
            pure_output: 是否只返回去掉首尾提示行的纯输出
            interval: 每轮等待间隔(s)
        Returns:
            str: 命令输出
        """
        self.channel_send_cmd(channel, cmd, time_out)
        return self.channel_recv_output(channel, special_end, wait_time, print_output, pure_output, interval)



    """
    内部使用
    """
    @staticmethod
    def channel_get__pure_output(buff):
        """
        获取通道命令的纯输出, 去掉首行的命令回显和末行的提示符。
        Args:
            buff: 命令输出
        Returns:
            str: 纯输出
        """
        lines = buff.splitlines()
        middle = lines[1:-1]
        if middle == []:
            return ""
        result = "\n".join(middle)
        return result

    @staticmethod
    def remove_backspaces_single_line(line: str) -> str:
        """
        处理单行文本中的控制字符, 回车回到行首, 退格回退一格。
        Args:
            line: 单行文本
        Returns:
            str: 处理后的文本
        """
        if not line:
            return ""

        n = len(line)
        # 转成list一次，后续直接索引操作
        chars = list(line)
        buffer = [' '] * n
        write_end = 0
        cursor = 0

        # 用局部变量减少属性查找
        backspace_chars = ('\b', '\x08')

        for char in chars:
            if char == '\r':
                cursor = 0
            elif char in backspace_chars:
                if cursor > 0:
                    cursor -= 1
            else:
                buffer[cursor] = char
                if cursor >= write_end:
                    write_end = cursor + 1
                cursor += 1

        return ''.join(buffer[:write_end])

    @staticmethod
    def remove_backspaces(text: str) -> str:
        """
        处理终端回显中的退格符, 逐行还原最终显示内容。
        Args:
            text: 多行文本
        Returns:
            str: 处理后的文本
        """
        if not text:
            return ""

        lines = text.split('\n')

        if len(lines) == 1:
            return SSHConnect.remove_backspaces_single_line(lines[0])

        # 预分配结果列表，避免动态扩展
        processed_lines = [''] * len(lines)
        for i, line in enumerate(lines):
            processed_lines[i] = SSHConnect.remove_backspaces_single_line(line)

        return '\n'.join(processed_lines)


    @staticmethod
    def get_end_str(buff, special_end):
        """
        判断通道输出是否已到达结尾提示符。
        Args:
            buff: 已接收的字节串
            special_end: 指定串尾(字节串), 为空时按内置提示符规则判断
        Returns:
            bool: True 表示已到结尾, 可停止接收
        """
        if special_end:
            endStr = buff.endswith(special_end)
        else:
            endStr = (
                    str(buff[-10:]).find('~ #') >= 0 or
                    buff.endswith(('[K').encode("utf-8")) or
                    buff.endswith(('# ').encode("utf-8")) or
                    buff.endswith(('#').encode("utf-8")) or
                    buff.endswith(('~ # ').encode("utf-8")) or
                    buff.endswith(('~# ').encode("utf-8")) or
                    buff.endswith((':~$ ').encode("utf-8")) or
                    buff.endswith(('~ # [m').encode("utf-8")) or
                    buff.endswith(('~ # [m').encode("utf-8")) or
                    buff.endswith(('~ # [m[K').encode("utf-8")) or
                    buff.endswith(('$ [0;39m').encode("utf-8")) or
                    buff.endswith((']$ ').encode("utf-8") or
                                  buff.endswith(':null').encode("utf-8") or
                                  buff.endswith('0] ').encode("utf-8") or
                                  buff.endswith('1] ').encode("utf-8")) or
                    buff.endswith(('> ').encode("utf-8")) or
                    buff.endswith(('password: ').encode("utf-8")) or
                    buff.endswith(('Password: ').encode("utf-8")) or
                    buff.endswith(("] ").encode("utf-8")) or
                    buff.endswith("bash-4.2$ ".encode("utf-8")) or
                    b2a_hex(buff)[-6:] == "1b5b4b" or
                    buff.endswith("): ".encode("utf-8")) or
                    buff.endswith("Ignore? ".encode("utf-8")) or
                    buff.endswith("Cancel? ".encode("utf-8")) or
                    buff.endswith(")：".encode("utf-8")) or
                    buff.endswith("-l".encode("utf-8")) or
                    buff.endswith("ix".encode("utf-8")) or
                    buff.endswith("accept): ".encode("utf-8")) or
                    buff.endswith("cap: ".encode("utf-8"))
            )
        # 特殊处理，port cat扫描报告时刚好存在某个接收的字节流以 # 结尾，导致cat内容不全
        if buff.endswith((" '#").encode("utf-8")):
            return False
        return endStr
