#!/bin/bash
# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

kernel_version=$(uname -r)
cur_version='17.6.9.1'

###################### 驱动及固件的安装 ######################
# $1 环境类型
# $2 卡类型
# $3 dpdk版本
driver_host_install() {
  pre_path="/root/deploy"
  cpu_type=$1
  arch=$2
  dpdkversion=$3
  if [[ $dpdkversion =~ "2111" ]]; then
    echo "dpdk版本21.11"
    dpdkpmd="21.11"
  elif [[ $dpdkversion =~ "2211" ]]; then
    echo "dpdk版本22.11"
    dpdkpmd="22.11"
  fi
  xiahuaxian="_"
  osname=$(cat /etc/system-release)
  echo $arch
  echo $cpu_type
  echo $osname
  echo "查看裸机传参是否生效"
  driver="/driver"
  firmware="/firmware"
  driver_path=$pre_path$driver
  firmware_path=$pre_path$firmware
  if [[ $osname =~ "openEuler release 22.03 (LTS-SP4)" ]]; then
    echo "openEuler22.03SP4系统分支"
    ospath="openEuler22.03SP4"
  elif [[ $osname =~ "openEuler release 22.03 (LTS-SP1)" ]]; then
    echo "openEuler22.03SP1系统分支"
    ospath="openEuler22.03SP1"
  elif [[ $osname =~ "ctyunos release 2.0.1" ]]; then
    echo "ctyunos release 2.0.1系统分支"
  fi

  if [[ $arch =~ "arm" ]]; then
    echo "sp670裸机驱动安装"
    hisdk3_rpm=$(find $driver_path/sdk/arm/$ospath/hisdk*.rpm | sort -V | tail -n 1)
    hinic3_rpm=$(find $driver_path/nic/arm/$ospath/hinic*.rpm | sort -V | tail -n 1)
    hinicadm3_rpm=$(find $pre_path/tools/hinicadm/hinicadm_arm/hinicadm3*.rpm | sort -V | tail -n 1)
    dpdk_sp600=$(find $driver_path/dpdk/DPDK_$dpdkversion$xiahuaxian$arch/openEuler20.03SP1/dpdk-sp600-pmd-$dpdkpmd*.rpm | sort -V | tail -n 1)
  elif [[ $arch =~ "x86" ]]; then
    echo "x86裸机驱动安装"
    hisdk3_rpm=$(find $driver_path/sdk/$ospath/hisdk*.rpm | sort -V | tail -n 1)
    hinic3_rpm=$(find $driver_path/nic/$ospath/hinic*.rpm | sort -V | tail -n 1)
    hinicadm3_rpm=$(find $pre_path/tools/hinicadm/hinicadm_x86/hinicadm3*.rpm | sort -V | tail -n 1)
    dpdk_sp600=$(find $driver_path/dpdk/DPDK_$dpdkversion$xiahuaxian$arch/openEuler20.03SP1/dpdk-sp600-pmd-$dpdkpmd*.rpm | sort -V | tail -n 1)
  fi
  if [[ $cpu_type =~ "sp670" ]]; then
    echo "sp670网卡固件查找"
    hinic3_flash=$(find $firmware_path/ -name Hinic3_flash.bin | grep hinic_flash_2x100ge)
  elif [[ $cpu_type =~ "sp680" ]]; then
    echo "sp680网卡固件查找"
    hinic3_flash=$(find $firmware_path/ -name Hinic3_flash.bin | grep hinic_flash_4x25ge)
  elif [[ $cpu_type =~ "tm280" ]]; then
    echo "tm280网卡固件查找"
  fi

  if [[ $cpu_type =~ "sp670" ]]; then
    echo "sp670驱动安装"
    oldhisdk3=$(rpm -qa | grep hisdk3)
    oldhinic3=$(rpm -qa | grep hinic3)
    oldhinicadm3=$(rpm -qa | grep hinicadm3)
    olddpdk=$(rpm -qa | grep dpdk-sp600)
    oldhibifur=$(rpm -qa | grep hibifur)

    rmmod hibifur3
    rmmod hinic3
    rmmod hisdk3
    rmmod hiudk3

    rpm -e $oldhibifur
    rpm -e $oldhinic3
    rpm -e $oldhisdk3
    rpm -e $oldhinicadm3
    rpm -e $olddpdk

    rpm -ivh $hisdk3_rpm
    rpm -ivh $hinic3_rpm
    rpm -ivh $hinicadm3_rpm
    rpm -ivh $dpdk_sp600 --nodeps --force

    modprobe hiudk3
    echo "hiudk3"
    modprobe hisdk3
    echo "加上hisdk3"
    modprobe hinic3
    echo "加上hinic3"

    echo $hisdk3_rpm
    echo $hinic3_rpm
    echo $hinicadm3_rpm
    echo $hinic3_flash
    echo $dpdk_sp600
    echo $oldhisdk3
    echo $oldhinicadm3

    hinicadm3 updatefw -i hinic0 -f $hinic3_flash -x 0 -or
  elif [[ $cpu_type =~ "cx5" ]]; then
    echo "CX5驱动固件自带，无需安装"
  elif [[ $cpu_type =~ "tm280" ]]; then
    echo "天翼云使用系统自带驱动固件，无需安装"
  fi

}


##########################################往虚机传文件##################
# $1 环境类型
# $2 卡类型
# $3 dpdk版本
dpdk_scpvm_driver() {
  pre_path="/root/deploy"
  cpu_type=$1
  arch=$2
  dpdkversion=$3
  echo "dpdk版本"
  echo $dpdkversion
  if [[ $dpdkversion =~ "2111" ]]; then
    echo "dpdk版本21.11"
    dpdkpmd="21.11"
  elif [[ $dpdkversion =~ "2211" ]]; then
    echo "dpdk版本22.11"
    dpdkpmd="22.11"
  fi
  xiahuaxian="_"
  osname=$(cat /etc/system-release)
  echo $arch
  echo $cpu_type
  echo $osname
  echo "查看虚机传参是否生效"
  driver_path=$pre_path/driver
  firmware_path=$pre_path/firmware
  if [[ $osname =~ "openEuler release 22.03 (LTS-SP4)" ]]; then
    echo "openEuler22.03SP4系统分支"
    ospath="openEuler22.03SP4"
  elif [[ $osname =~ "openEuler release 22.03 (LTS-SP1)" ]]; then
    echo "openEuler22.03SP1系统分支"
    ospath="openEuler22.03SP1"
  fi

  if [[ $arch =~ "arm" ]]; then
    echo "sp670虚机驱动安装"
    hisdk3_rpm=$(find $driver_path/sdk/arm/$ospath/hisdk*.rpm | sort -V | tail -n 1)
    hinic3_rpm=$(find $driver_path/nic/arm/$ospath/hinic*.rpm | sort -V | tail -n 1)
    hinicadm3_rpm=$(find $pre_path/tools/hinicadm/hinicadm_arm/hinicadm3*.rpm | sort -V | tail -n 1)
    dpdk_sp600=$(find $driver_path/dpdk/DPDK_$dpdkversion$xiahuaxian$arch/openEuler20.03SP1/dpdk-sp600-pmd-$dpdkpmd*.rpm | sort -V | tail -n 1)
  elif [[ $arch =~ "x86" ]]; then
    echo "x86虚机驱动安装"
    hisdk3_rpm=$(find $driver_path/sdk/$ospath/hisdk*.rpm | sort -V | tail -n 1)
    hinic3_rpm=$(find $driver_path/nic/$ospath/hinic*.rpm | sort -V | tail -n 1)
    hinicadm3_rpm=$(find $pre_path/tools/hinicadm/hinicadm_x86/hinicadm3*.rpm | sort -V | tail -n 1)
    dpdk_sp600=$(find $driver_path/dpdk/DPDK_$dpdkversion$xiahuaxian$arch/openEuler20.03SP1/dpdk-sp600-pmd-$dpdkpmd*.rpm | sort -V | tail -n 1)
  fi

  if [[ $cpu_type =~ "sp670" ]]; then
    echo "sp670驱动安装"
    oldhisdk3=$(rpm -qa | grep hisdk3)
    oldhinic3=$(rpm -qa | grep hinic3)
    oldhinicadm3=$(rpm -qa | grep hinicadm3)
    olddpdk=$(rpm -qa | grep dpdk-sp600)


    rmmod hinic3
    rmmod hisdk3
    rmmod hiudk3

    rpm -e $oldhinic3
    rpm -e $oldhisdk3
    rpm -e $oldhinicadm3
    rpm -e $olddpdk

    rpm -ivh $hisdk3_rpm
    rpm -ivh $hinic3_rpm
    rpm -ivh $hinicadm3_rpm
    rpm -ivh $dpdk_sp600 --nodeps --force
    echo "安装驱动完成"

    modprobe hiudk3
    echo "hiudk3"
    modprobe hisdk3
    echo "加上hisdk3"
    modprobe hinic3
    echo "加上hinic3"

    echo "modprobe驱动完成"
    echo $hisdk3_rpm
    echo $hinic3_rpm
    echo $hinicadm3_rpm
    echo $hinic3_flash
    echo $dpdk_sp600
    echo $oldhisdk3
    echo $oldhinicadm3
  elif [[ $cpu_type =~ "cx5" ]]; then
    echo "CX5驱动固件自带，无需安装"
  fi
}



case ${1} in
driver_host_install)
  driver_host_install "$2" "$3" "$4" # $2 环境类型 $3 卡类型 $4 dpdk版本
  ;;
dpdk_scpvm_driver)
  dpdk_scpvm_driver "$2" "$3" "$4" # $2 环境类型 $3 卡类型 $4 dpdk版本
  ;;
esac
