/*
 * Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
 * SPDX-License-Identifier: MulanPSL-2.0
 * THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
 * EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
 * MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
 *
 * 保活机制测试 demo。
 * 由 workspace/knet/保活机制测试/keepalive.c 改造，只增加三件事：
 *   1) 保活参数命令行化（keep_idle / keep_interval / keep_count）；
 *   2) 阶段标记（stdout 逐行打印，供用例按行匹配，见 automation/criteria.md C-18）；
 *   3) 服务端多连接保持（老连接不关闭，同时接受新连接，第五阶段的重连才可观测）。
 *
 * 用法:
 *   ./keepalive <server|client> <server_ip> <client_ip> [keep_idle keep_interval keep_count]
 * 不传后三个参数时使用表格默认值 4 秒 / 1 秒 / 15 次，仍显式 setsockopt。
 */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#include <time.h>
#include <signal.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/select.h>
#include <netinet/tcp.h>
#include <netinet/in.h>

#define PORT 12345
#define MAX_CONN 8
#define DATA_SECONDS 3
#define SEND_INTERVAL_MS 200
#define SENTINEL "KEEPALIVE_DATA_END"
#define SENTINEL_LEN (sizeof(SENTINEL) - 1)
#define RECV_BUF 1024

#define DEFAULT_KEEP_IDLE 4
#define DEFAULT_KEEP_INTERVAL 1
#define DEFAULT_KEEP_COUNT 15

static char *server_ip = "";
static char *client_ip = "";
static int keep_idle = DEFAULT_KEEP_IDLE;
static int keep_interval = DEFAULT_KEEP_INTERVAL;
static int keep_count = DEFAULT_KEEP_COUNT;

typedef struct keepalive_conn {
    int fd;
    int sending;
    double start_time;
    double last_send;
    char peer[64];
} keepalive_conn;

static double now_ts(void)
{
    struct timespec ts;

    clock_gettime(CLOCK_REALTIME, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1000000000.0;
}

static void mark(const char *fmt, ...)
{
    va_list args;

    va_start(args, fmt);
    vprintf(fmt, args);
    va_end(args);
    printf(" ts=%.6f\n", now_ts());
    fflush(stdout);
}

static void set_tcp_keepalive(int sockfd)
{
    int on = 1;

    if (setsockopt(sockfd, SOL_SOCKET, SO_KEEPALIVE, &on, sizeof(on)) == -1) {
        perror("setsockopt SO_KEEPALIVE");
        return -1;
    }
    if (setsockopt(sockfd, IPPROTO_TCP, TCP_KEEPIDLE, &keep_idle, sizeof(keep_idle)) == -1) {
        perror("setsockopt TCP_KEEPIDLE");
        return -1;
    }
    if (setsockopt(sockfd, IPPROTO_TCP, TCP_KEEPINTVL, &keep_interval, sizeof(keep_interval)) == -1) {
        perror("setsockopt TCP_KEEPINTVL");
        return -1;
    }
    if (setsockopt(sockfd, IPPROTO_TCP, TCP_KEEPCNT, &keep_count, sizeof(keep_count)) == -1) {
        perror("setsockopt TCP_KEEPCNT");
        return -1;
    }
}

static void peer_name(struct sockaddr_in *addr, char *out, size_t out_len)
{
    char ip[INET_ADDRSTRLEN] = {0};

    inet_ntop(AF_INET, &addr->sin_addr, ip, sizeof(ip));
    snprintf(out, out_len, "%s:%d", ip, ntohs(addr->sin_port));
}

static int create_listen_socket(void)
{
    int listen_fd;
    int reuse = 1;
    struct sockaddr_in server_addr;

    if ((listen_fd = socket(AF_INET, SOCK_STREAM, 0)) == -1) {
        perror("socket");
        return -1;
    }
    setsockopt(listen_fd, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse));

    memset(&server_addr, 0, sizeof(server_addr));
    server_addr.sin_family = AF_INET;
    server_addr.sin_port = htons(PORT);
    if (inet_pton(AF_INET, server_ip, &server_addr.sin_addr) <= 0) {
        perror("inet_pton");
        return -1;
    }
    if (bind(listen_fd, (struct sockaddr *)&server_addr, sizeof(server_addr)) == -1) {
        perror("bind");
        return -1;
    }
    if (listen(listen_fd, MAX_CONN) == -1) {
        perror("listen");
        return -1;
    }
    set_tcp_keepalive(listen_fd);
    return listen_fd;
}

static void server(void)
{
    keepalive_conn conns[MAX_CONN];
    int conn_num = 0;
    int listen_fd;
    int flags;
    char msg[] = "Hello, this is server data!";

    listen_fd = create_listen_socket();
    flags = fcntl(listen_fd, F_GETFL, 0);
    fcntl(listen_fd, F_SETFL, flags | O_NONBLOCK);

    mark("KEEPALIVE_SERVER_READY %s:%d keep_idle=%d keep_interval=%d keep_count=%d",
         server_ip, PORT, keep_idle, keep_interval, keep_count);

    while (1) {
        fd_set read_set;
        struct timeval timeout;
        double now;
        int index;

        FD_ZERO(&read_set);
        FD_SET(listen_fd, &read_set);
        timeout.tv_sec = 0;
        timeout.tv_usec = 50000;

        if (select(listen_fd + 1, &read_set, NULL, NULL, &timeout) > 0) {
            struct sockaddr_in client_addr;
            socklen_t addr_len = sizeof(client_addr);
            int client_fd = accept(listen_fd, (struct sockaddr *)&client_addr, &addr_len);

            if (client_fd >= 0 && conn_num < MAX_CONN) {
                set_tcp_keepalive(client_fd);
                conns[conn_num].fd = client_fd;
                conns[conn_num].sending = 1;
                conns[conn_num].start_time = now_ts();
                conns[conn_num].last_send = 0.0;
                peer_name(&client_addr, conns[conn_num].peer, sizeof(conns[conn_num].peer));
                mark("KEEPALIVE_SERVER_ACCEPTED %s", conns[conn_num].peer);
                conn_num++;
            } else if (client_fd >= 0) {
                close(client_fd);
            }
        }

        now = now_ts();
        for (index = 0; index < conn_num; index++) {
            keepalive_conn *conn = &conns[index];

            if (!conn->sending) {
                /* 老连接不关闭，保持空闲，保活由内核定时器负责 */
                continue;
            }
            if (now - conn->start_time >= DATA_SECONDS) {
                if (send(conn->fd, SENTINEL, strlen(SENTINEL), 0) == -1) {
                    perror("send");
                }
                mark("KEEPALIVE_DATA_END %s", conn->peer);
                conn->sending = 0;
                continue;
            }
            if (now - conn->last_send >= SEND_INTERVAL_MS / 1000.0) {
                if (send(conn->fd, msg, strlen(msg), 0) == -1) {
                    perror("send");
                }
                conn->last_send = now;
            }
        }
    }
}

/*
 * 判断这次 recv 的数据里是否出现结束哨兵。
 * TCP 既不保证哨兵独占一个报文, 也不保证它不被拆在两次 recv 之间:
 * 前者直接在本段里找, 后者把上一段的尾巴拼到本段前面再找一次。
 */
static int contains_sentinel(const char *tail, size_t tail_len, const char *chunk)
{
    char joined[SENTINEL_LEN + RECV_BUF + 1];
    size_t chunk_len = strlen(chunk);

    if (strstr(chunk, SENTINEL) != NULL) {
        return 1;
    }
    if (tail_len == 0 || tail_len + chunk_len > sizeof(joined) - 1) {
        return 0;
    }
    memcpy(joined, tail, tail_len);
    memcpy(joined + tail_len, chunk, chunk_len);
    joined[tail_len + chunk_len] = '\0';
    return strstr(joined, SENTINEL) != NULL;
}

static void client(void)
{
    int client_fd;
    int keep_running = 1;
    struct sockaddr_in server_addr;
    struct sockaddr_in local_addr;
    socklen_t local_len = sizeof(local_addr);
    char local_ip[INET_ADDRSTRLEN] = {0};
    char buffer[RECV_BUF];
    char tail[SENTINEL_LEN + 1];
    size_t tail_len = 0;
    int data_end_seen = 0;

    memset(tail, 0, sizeof(tail));

    if ((client_fd = socket(AF_INET, SOCK_STREAM, 0)) == -1) {
        perror("socket");
        return;
    }

    memset(&server_addr, 0, sizeof(server_addr));
    server_addr.sin_family = AF_INET;
    server_addr.sin_port = htons(PORT);
    if (inet_pton(AF_INET, server_ip, &server_addr.sin_addr) <= 0) {
        perror("inet_pton");
        return;
    }
    if (connect(client_fd, (struct sockaddr *)&server_addr, sizeof(server_addr)) == -1) {
        perror("connect");
        return;
    }
    set_tcp_keepalive(client_fd);

    if (getsockname(client_fd, (struct sockaddr *)&local_addr, &local_len) == 0) {
        inet_ntop(AF_INET, &local_addr.sin_addr, local_ip, sizeof(local_ip));
    } else {
        snprintf(local_ip, sizeof(local_ip), "%s", client_ip);
    }
    mark("KEEPALIVE_CLIENT_READY %s:%d", local_ip, ntohs(local_addr.sin_port));

    while (keep_running) {
        ssize_t recv_bytes = recv(client_fd, buffer, sizeof(buffer) - 1, 0);

        if (recv_bytes > 0) {
            size_t chunk_len = (size_t)recv_bytes;

            buffer[chunk_len] = '\0';
            if (!data_end_seen && contains_sentinel(tail, tail_len, buffer)) {
                mark("KEEPALIVE_CLIENT_DATA_END");
                data_end_seen = 1;
            }
            /* 保留本次数据的尾巴, 下次 recv 与它拼起来再找一次哨兵 */
            tail_len = chunk_len < SENTINEL_LEN ? chunk_len : SENTINEL_LEN - 1;
            memcpy(tail, buffer + chunk_len - tail_len, tail_len);
            continue;
        }
        if (recv_bytes == 0) {
            printf("server closed the connection\n");
            keep_running = 0;
        } else if (errno == EINTR) {
            continue;
        } else {
            perror("recv");
            keep_running = 0;
        }
    }

    mark("KEEPALIVE_CLIENT_CLOSED");
    close(client_fd);
}

int main(int argc, char *argv[])
{
    if (argc != 4 && argc != 7) {
        fprintf(stderr, "Usage: %s <server|client> <server ip> <client ip> [keep_idle keep_interval keep_count]\n",
                argv[0]);
        return -1;
    }

    server_ip = argv[2];
    client_ip = argv[3];
    if (argc == 7) {
        keep_idle = atoi(argv[4]);
        keep_interval = atoi(argv[5]);
        keep_count = atoi(argv[6]);
    }

    /* stdout 走管道时默认全缓冲，阶段标记必须逐行可见 */
    setvbuf(stdout, NULL, _IOLBF, 0);
    signal(SIGPIPE, SIG_IGN);

    if (strcmp(argv[1], "server") == 0) {
        server();
    } else if (strcmp(argv[1], "client") == 0) {
        client();
    } else {
        fprintf(stderr, "Invalid argument. Use 'server' or 'client'.\n");
        return -1;
    }
    return 0;
}
