#!/usr/bin/python
# -*-coding:utf-8 -*-
# pylint: disable=duplicate-code
u"""
:创建时间: 2025/10/22 15:18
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
import re
import warnings


def fix(s):
    return re.subn(
        r'''(?s)createNode\s+script\s+-n\s*["']maya_secure_system_scriptNode["'].*?setAttr\s+["']\.b["']\s+-type\s+["']string["']\s*\(.*?setAttr\s+["']\.st["']\s*2;.*?setAttr\s+["']\.stp["']\s*1;''',
        lambda m: '',
        s,
        re.MULTILINE | re.DOTALL
    )[0]
s = open('Virus/Virus.ma', 'r', encoding='gbk').read()
new = fix(s)
with open('Virus/Fixed_Virus.ma', 'w', encoding='gbk') as f:
    f.write(new)


if __name__ == '__main__':
    pass
