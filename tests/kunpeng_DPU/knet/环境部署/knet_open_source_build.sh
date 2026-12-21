#!/bin/bash
# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

# 用法示例:
#   ./knet_open_source_build.sh --dpdk-pkt dpdk-21.11.7.tar.gz --proxy "addr@ip:port"
#   ./knet_open_source_build.sh --dpdk-pkt dpdk-23.11.6.tar.xz --proxy "addr@ip:port" --knet_commit <id> --dpdk_commit <id>
#   ./knet_open_source_build.sh --dpdk-pkt dpdk-21.11.7.zip --proxy "addr@ip:port"
#
# 定位时只重编一侧（debug 开关，省掉另一侧约 1.5~4 分钟的编译）:
#   ./knet_open_source_build.sh --dpdk-pkt dpdk-21.11.7.tar.gz --dpdk_commit <id> --only dpdk
#   ./knet_open_source_build.sh --dpdk-pkt dpdk-21.11.7.tar.gz --knet_commit <id> --only knet
#
# 说明:
#   1. --dpdk-pkt 传 dpdk 源码包名(支持 .tar.gz/.tar.xz/.zip), 脚本按包名解析版本后在环境上解压;
#   2. 编译前检查 knet 编译依赖, 依赖缺失时打印缺失列表并直接返回失败;
#   3. --only knet 且未传 --dpdk-pkt 时, 使用 knet 仓库自带的 dpdk 源码, 不做替换.

# git commit id 可选
KNET_COMMIT_ID=""
DPDK_COMMIT_ID=""
# dpdk 源码包名, 如 dpdk-21.11.7.tar.gz / dpdk-21.11.7.zip
DPDK_PKT=""
# 由 --dpdk-pkt 源码包名解析出的 dpdk 版本
DPDK_VERSION=""
PROXY=""
# 编译范围: all(默认, knet+dpdk) / knet / dpdk
BUILD_SCOPE="all"

# git仓库和分支
KNET_REPO_URL="https://atomgit.com/openeuler/knet.git"
KNET_REPO_BRANCH="master"
KNET_REPO_NAME="knet"

DPDK_REPO_URL="https://atomgit.com/openeuler/dpdk.git"
DPDK_REPO_BRANCH="hinic3_master"
DPDK_REPO_NAME="dpdk"

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# knet 编译安装依赖, 缺一不可
DEP_PACKAGES=(
    libcap-devel
    tar
    gzip
    rpm-build
    jq
    git
    gcc
    meson
    ninja-build
    numactl-devel
    python3-pyelftools
    libnl3
    libnl3-devel
    libatomic
)

log_file="/home/nfs/knet_deploy.log"
log_prefix="[$(date '+%Y-%m-%d %H:%M:%S')] [$(hostname)]"
knet_files_to_check=(
    "/usr/lib64/libknet_frame.so"
    "/usr/lib64/libknet_core.so"
    "/usr/lib64/libdpstack.so"
    "/usr/bin/knet_mp_daemon"
)
dpdk_files_to_check=(
    "/usr/lib64/librte_net_hinic3.so"
)
files_to_check=("${knet_files_to_check[@]}" "${dpdk_files_to_check[@]}")


# 是否虚机环境(虚机只安装宿主机预编译产物, 不做编译)
is_virtual_machine() {
    if command -v systemd-detect-virt >/dev/null 2>&1 && systemd-detect-virt >/dev/null 2>&1; then
        return 0
    fi
    return 1
}


# 检查 knet 编译安装依赖, 缺少依赖直接返回失败
check_dependencies() {
    local missing=()
    local pkg

    if ! command -v rpm >/dev/null 2>&1; then
        echo "错误: 未找到 rpm 命令, 无法检查 knet 编译依赖"
        return 1
    fi

    for pkg in "${DEP_PACKAGES[@]}"; do
        if ! rpm -q "$pkg" >/dev/null 2>&1; then
            missing+=("$pkg")
        fi
    done

    if [ ${#missing[@]} -ne 0 ]; then
        echo "错误: knet 编译安装缺少以下依赖: ${missing[*]}"
        echo "请先在环境上执行: yum install -y ${DEP_PACKAGES[*]}"
        return 1
    fi

    echo "*** 编译依赖检查通过 ***"
    return 0
}


# 解压 dpdk 源码包(支持 tar.gz/tar.xz/zip), 在当前工作目录解压
extract_dpdk_pkt() {
    local pkt="$1"

    case "$pkt" in
        *.zip)
            if ! command -v unzip >/dev/null 2>&1; then
                echo "错误: 解压 zip 源码包需要 unzip 命令, 请先执行: yum install -y unzip"
                return 1
            fi
            unzip -o -q "$pkt" || {
                echo "错误: 解压 zip 源码包失败: $pkt"
                return 1
            }
            ;;
        *.tar.gz|*.tar.xz|*.tgz|*.txz)
            tar -xf "$pkt" || {
                echo "错误: 解压 tar 源码包失败: $pkt"
                return 1
            }
            ;;
        *)
            echo "错误: 不支持的 dpdk 源码包格式: $pkt"
            return 1
            ;;
    esac
    return 0
}


# 根据 --dpdk-pkt 源码包名确定源码包路径/版本/解压目录
resolve_dpdk_pkt() {
    local pkg_name=""

    if [ -z "$DPDK_PKT" ]; then
        echo "错误: 编译 dpdk 时必须通过 --dpdk-pkt 指定 dpdk 源码包名, 例如 dpdk-21.11.7.tar.gz 或 dpdk-21.11.7.zip"
        return 1
    fi

    case "$DPDK_PKT" in
        */*) DPDK_TARBALL="$DPDK_PKT" ;;
        *)   DPDK_TARBALL="$SCRIPT_DIR/$DPDK_PKT" ;;
    esac
    if [ ! -f "$DPDK_TARBALL" ]; then
        echo "错误: dpdk 源码包不存在: $DPDK_TARBALL"
        return 1
    fi

    pkg_name=$(basename "$DPDK_TARBALL")
    case "$pkg_name" in
        dpdk-*.tar.gz)
            DPDK_VERSION="${pkg_name#dpdk-}"
            DPDK_VERSION="${DPDK_VERSION%.tar.gz}"
            ;;
        dpdk-*.tar.xz)
            DPDK_VERSION="${pkg_name#dpdk-}"
            DPDK_VERSION="${DPDK_VERSION%.tar.xz}"
            ;;
        dpdk-*.zip)
            DPDK_VERSION="${pkg_name#dpdk-}"
            DPDK_VERSION="${DPDK_VERSION%.zip}"
            ;;
        *)
            echo "错误: dpdk 源码包名需符合 dpdk-<版本>.tar.gz、dpdk-<版本>.tar.xz 或 dpdk-<版本>.zip, 当前为: $pkg_name"
            return 1
            ;;
    esac

    if [ "${pkg_name##*.}" = "zip" ] && ! command -v unzip >/dev/null 2>&1; then
        echo "错误: 当前为 zip 源码包, 但环境上未找到 unzip 命令, 请先执行: yum install -y unzip"
        return 1
    fi

    DPDK_STABLE_DIR="dpdk-stable-$DPDK_VERSION"
    echo "*** dpdk 源码包: $DPDK_TARBALL (版本: $DPDK_VERSION, 解压目录: $DPDK_STABLE_DIR) ***"
    return 0
}


knet_build() {
    echo "*** 开始下载knet代码... ***"
    echo ""

    cd "$SCRIPT_DIR" || {
        echo "错误: 无法切换到 $SCRIPT_DIR 目录"
        exit 1
    }

    if [ "$KNET_REPO_NAME" != "knet" ]; then
        echo "错误: 项目路径错误"
        exit 1
    fi

    if [ -d "$KNET_REPO_NAME" ]; then
        echo "目录 $KNET_REPO_NAME 已存在,跳过下载"
    else
        git clone "$KNET_REPO_URL" -b "$KNET_REPO_BRANCH" || {
            echo "错误: 克隆仓库失败"
            exit 1
        }
    fi

    cd "$KNET_REPO_NAME" || {
        echo "错误: 无法进入目录 $KNET_REPO_NAME"
        exit 1
    }

    echo "*** 开始执行构建脚本... ***"
    latest_commit=$(git log -1 --pretty=format:"%H")

    if [ "$KNET_COMMIT_ID" != "" ]; then
        if [ "$latest_commit" != "$KNET_COMMIT_ID" ]; then
            echo "正在切换到commit: $KNET_COMMIT_ID"
            git checkout -f "$KNET_COMMIT_ID"

            if [ $? -eq 0 ]; then
                echo "切换到commit: $KNET_COMMIT_ID"
            else
                echo "切换到commit: $KNET_COMMIT_ID 失败!"
                exit 1
            fi
        fi
    fi

    latest_commit=$(git log -1 --pretty=format:"%H")
    echo "当前commit id:$latest_commit"
    echo "*** 开始编译knet ***"
    if is_virtual_machine; then
        echo "虚机环境, 直接安装knet(前提虚机与宿主机OS一致,且宿主机已编译好)"
        rpm -Uvh build/rpmbuild/RPMS/knet-1.6.0.aarch64.rpm --nodeps --force || {
            echo "错误: 安装knet失败"
            exit 1
        }
        echo "$log_prefix K-NET当前commit id:$latest_commit 安装成功" >> "$log_file"
        return 0
    fi

    # 使用 --dpdk-pkt 源码包填充 knet/opensource/dpdk
    # 新版本 knet 仓库已不再携带 dpdk 源码(opensource/dpdk 不存在), 此时直接解压源码包;
    # 老版本携带 dpdk 源码时也统一用传入源码包覆盖, 保证编译使用的 dpdk 版本与透传一致.
    if [ -n "$DPDK_TARBALL" ] && [ -n "$DPDK_VERSION" ]; then
        if [ -f ./opensource/dpdk/VERSION ]; then
            echo "knet 自带的 dpdk 版本: $(cat ./opensource/dpdk/VERSION)"
        else
            echo "knet 仓库未携带 opensource/dpdk/VERSION, 直接使用 --dpdk-pkt 源码包"
        fi
        echo "开始解压并使用 dpdk 源码包: $DPDK_TARBALL (版本: $DPDK_VERSION)"
        mkdir -p ./opensource || {
            echo "错误: 创建 opensource 目录失败"
            exit 1
        }
        cp -f "$DPDK_TARBALL" ./opensource/ || {
            echo "错误: 拷贝dpdk源码包失败"
            exit 1
        }
        pushd ./opensource >/dev/null || {
            echo "错误: 无法进入 ./opensource 目录"
            exit 1
        }
        rm -rf "$DPDK_STABLE_DIR" ./dpdk
        extract_dpdk_pkt "$(basename "$DPDK_TARBALL")" || {
            popd >/dev/null
            exit 1
        }
        if [ ! -d "$DPDK_STABLE_DIR" ]; then
            echo "错误: 解压后未找到目录 $DPDK_STABLE_DIR"
            popd >/dev/null
            exit 1
        fi
        mv "$DPDK_STABLE_DIR" dpdk || {
            echo "错误: 替换 knet/opensource/dpdk 失败"
            popd >/dev/null
            exit 1
        }
        popd >/dev/null
    elif [ ! -f ./opensource/dpdk/VERSION ]; then
        echo "错误: 未传 --dpdk-pkt, 且 knet 仓库未携带 opensource/dpdk 源码"
        exit 1
    fi

    if [ -f "build.py" ]; then
        python3 build.py rpm || {
            echo "错误: 构建脚本执行失败"
            exit 1
        }
    else
        echo "错误: build.py 文件不存在"
        echo "当前目录文件列表:"
        ls -la
        exit 1
    fi

    echo "*** 开始安装knet ***"
    rpm -Uvh build/rpmbuild/RPMS/knet-1.6.0.aarch64.rpm --nodeps --force || {
        echo "错误: 安装knet失败"
        exit 1
    }

    echo "$log_prefix K-NET当前commit id:$latest_commit 安装成功" >> "$log_file"
}

dpdk_build() {
    echo "*** 开始下载dpdk代码... ***"
    echo ""

    cd "$SCRIPT_DIR" || {
        echo "错误: 无法切换到 $SCRIPT_DIR 目录"
        exit 1
    }

    if [ "$DPDK_REPO_NAME" != "dpdk" ]; then
        echo "错误: 项目路径错误"
        exit 1
    fi

    if [ -d "$DPDK_REPO_NAME" ]; then
        echo "目录 $DPDK_REPO_NAME 已存在,跳过下载"
    else
        git clone "$DPDK_REPO_URL" -b "$DPDK_REPO_BRANCH" || {
            echo "错误: 克隆仓库失败"
            exit 1
        }
    fi

    # 虚机环境处理, 按dpdk版本区分:
    # 21.11.7 直接拷贝hinic3的so, 其他版本(如23.11.6)执行ninja install
    if is_virtual_machine; then
        if [ "$DPDK_VERSION" = "21.11.7" ]; then
            echo "虚机环境, 直接拷贝dpdk so(前提虚机与宿主机OS一致,且宿主机已编译好)"
            so_dir="./$DPDK_STABLE_DIR/build/drivers"
            copied=0
            for so_file in "$so_dir/librte_net_hinic3.so" "$so_dir/librte_net_hinic3.so.22" "$so_dir/librte_net_hinic3.so.22.0"; do
                if [ -f "$so_file" ]; then
                    sudo cp -d "$so_file" /usr/lib64/ || {
                        echo "错误: 拷贝libso失败"
                        exit 1
                    }
                    copied=1
                fi
            done
            if [ "$copied" -eq 0 ]; then
                echo "错误: 未找到 $so_dir/librte_net_hinic3.so*"
                exit 1
            fi
            echo "$log_prefix DPDK版本:$DPDK_VERSION 安装成功" >> "$log_file"
            return 0
        else
            echo "虚机环境, 直接安装dpdk(前提虚机与宿主机OS一致,且宿主机已编译好)"
            pushd "$DPDK_STABLE_DIR" || {
                echo "错误: 无法进入目录 $DPDK_STABLE_DIR"
                exit 1
            }
            ninja install -C build
            ninja_rc=$?
            popd
            if [ "$ninja_rc" -eq 0 ]; then
                return 0
            else
                echo "错误: DPDK 安装失败"
                exit 1
            fi
        fi
    fi

    # 安装dpdk需要当前路径有一份源码，并且要干净没编过的
    echo "*** 解压 $DPDK_VERSION ***"
    rm -rf "$DPDK_STABLE_DIR"
    extract_dpdk_pkt "$DPDK_TARBALL" || exit 1

    if [ -d "$DPDK_STABLE_DIR" ]; then
        echo "获取到 $DPDK_STABLE_DIR 路径"
    else
        echo "错误: 解压后未找到 $DPDK_STABLE_DIR, 安装dpdk需要当前路径有一份源码"
        exit 1
    fi

    cd "$DPDK_REPO_NAME" || {
        echo "错误: 无法进入目录 $DPDK_REPO_NAME"
        exit 1
    }

    echo "*** 开始执行构建脚本... ***"
    latest_commit=$(git log -1 --pretty=format:"%H")

    if [ "$DPDK_COMMIT_ID" != "" ]; then
        if [ "$latest_commit" != "$DPDK_COMMIT_ID" ]; then
            echo "正在切换到commit: $DPDK_COMMIT_ID"
            git checkout -f "$DPDK_COMMIT_ID"

            if [ $? -eq 0 ]; then
                echo "切换到commit: $DPDK_COMMIT_ID"
            else
                echo "错误: 切换到commit: $DPDK_COMMIT_ID 失败!"
                exit 1
            fi
        fi
    fi

    latest_commit=$(git log -1 --pretty=format:"%H")
    echo "当前commit id:$latest_commit"
    echo "*** 开始编译构建dpdk ***"

    sh install.sh "../$DPDK_STABLE_DIR" install || {
        echo "错误: install 执行失败"
        exit 1
    }

    cd "../$DPDK_STABLE_DIR" || {
        echo "错误: 无法进入目录 ../$DPDK_STABLE_DIR"
        exit 1
    }
    meson -Ddisable_drivers=net/cnxk -Dibverbs_link=dlopen -Dplatform=generic -Denable_kmods=false -Dprefix=/usr build || {
        echo "错误: dpdk meson 配置失败"
        exit 1
    }
    ninja -C build || {
        echo "错误: dpdk 编译失败"
        exit 1
    }
    ninja install -C build || {
        echo "错误: dpdk 安装失败"
        exit 1
    }

    ls -l /usr/lib64/librte_net_hinic3.so*
    sudo ldconfig

    echo "$log_prefix DPDK当前commit id:$latest_commit 安装成功" >> "$log_file"
}


main() {
    echo "*** 开始执行一键下载编译脚本 ***"
    echo ""

    # 解析命名参数
    while [[ $# -gt 0 ]]; do
        echo "解析到参数: [$1] [$2]"
        case $1 in
            --knet_commit)
                KNET_COMMIT_ID="$2"
                shift 2
                ;;
            --dpdk_commit)
                DPDK_COMMIT_ID="$2"
                shift 2
                ;;
            --dpdk-pkt|--dpdk_pkt)
                DPDK_PKT="$2"
                shift 2
                ;;
            --proxy)
                PROXY="$2"
                shift 2
                ;;
            --only)
                BUILD_SCOPE="$2"
                shift 2
                ;;
            *)
                echo "未知参数: $1"
                exit 1
                ;;
        esac
    done

    # 参数校验
    case "$BUILD_SCOPE" in
        knet|dpdk|all)
            ;;
        both)
            BUILD_SCOPE="all"
            ;;
        *)
            echo "错误: --only 只支持 knet / dpdk / all（收到: $BUILD_SCOPE）"
            exit 1
            ;;
    esac
    echo "编译范围: $BUILD_SCOPE"

    # 有 dpdk 源码包或需要编译 dpdk 时, 先确认源码包可用
    if [ -n "$DPDK_PKT" ] || [ "$BUILD_SCOPE" != "knet" ]; then
        resolve_dpdk_pkt || exit 1
    fi

    # 编译依赖检查(虚机只装宿主机预编译产物, 不编译, 跳过检查)
    if is_virtual_machine; then
        echo "当前为虚机环境, 使用宿主机预编译产物, 跳过编译依赖检查"
    else
        check_dependencies || exit 1
    fi

    git config --global http.sslverify false
    # 通过 --proxy 传入http代理(可选, 内网环境可不传)
    if [ -n "$PROXY" ]; then
        export https_proxy="$PROXY"
        export http_proxy="$PROXY"
    fi

    build_start=$(date +%s)
    case "$BUILD_SCOPE" in
        knet)
            files_to_check=("${knet_files_to_check[@]}")
            knet_build
            ;;
        dpdk)
            files_to_check=("${dpdk_files_to_check[@]}")
            dpdk_build
            ;;
        *)
            files_to_check=("${knet_files_to_check[@]}" "${dpdk_files_to_check[@]}")
            knet_build
            dpdk_build
            ;;
    esac
    echo "编译范围 $BUILD_SCOPE 耗时 $(( $(date +%s) - build_start ))s"

    # 文件检查和日志记录
    for file in "${files_to_check[@]}"; do
        if [ -f "$file" ]; then
            mod_date=$(stat -c "%y" "$file" 2>/dev/null | awk '{print $1" "$2}' | cut -d'.' -f1)
            if [ -n "$mod_date" ]; then
                echo "$log_prefix DATE: $mod_date $file" >> "$log_file"
            else
                echo "$log_prefix 错误: 无法获取 $file 的日期" >> "$log_file"
            fi
        else
            echo "$log_prefix 警告: 文件 $file 不存在" >> "$log_file"
        fi
    done

    if [ -n "$PROXY" ]; then
        unset http_proxy
        unset https_proxy
    fi
    echo ""
    echo "*** 一键下载编译脚本执行成功 ***"
    echo ""
    echo "BUILD_SCOPE=$BUILD_SCOPE"
    echo "BUILD KNET ALL SUCCESS"
}

main "$@"
