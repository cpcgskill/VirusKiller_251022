#!/usr/bin/python
# -*-coding:utf-8 -*-
# pylint: disable=duplicate-code
u"""
:创建时间: 2025/10/22 16:05
:作者: 苍之幻灵
:我的主页: https://cpcgskill.com
:Github: https://github.com/cpcgskill
:QQ: 2921251087
:aboutcg: https://www.aboutcg.org/teacher/54335
:bilibili: https://space.bilibili.com/351598127
:爱发电: https://afdian.net/@Phantom_of_the_Cang

"""
from __future__ import unicode_literals, print_function, division

# pylint: enable=duplicate-code

from cpform.widget.core import *
import cpform.docker as docker


def cleanup_maya_persistence_callback():
    import cleanup_maya_persistence_gui
    cleanup_maya_persistence_gui.show()


def scan_maya_assets_ioc_callback():
    import scan_maya_assets_ioc_gui
    scan_maya_assets_ioc_gui.show()


def show():
    docker.default_docker(
        form=VBoxLayout(
            childs=[
                Button(
                    '修复Maya病毒感染',
                    func=cleanup_maya_persistence_callback
                ),
                Button(
                    '扫描&修复Maya文件病毒感染',
                    func=scan_maya_assets_ioc_callback
                ),
            ],
            align='top'
        ),
        name='VirusKiller_251022',
        title='VirusKiller Maya修复工具',
    )


if __name__ == '__main__':
    show()
