# -*-coding:utf-8 -*-
# pylint: disable=duplicate-code
u"""
:创建时间: 2022/10/22 3:50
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
import os, sys, glob, re, shutil, stat, hashlib, logging, warnings
from datetime import datetime


try:
    from PyQt6.QtWidgets import *
    from PyQt6.QtCore import *
    from PyQt6.QtGui import *

    gui_runtime = 'PyQt6'
except ImportError:
    try:
        from PySide6.QtGui import *
        from PySide6.QtCore import *
        from PySide6.QtWidgets import *

        gui_runtime = 'PySide6'
    except ImportError:
        try:
            from PyQt5.QtWidgets import *
            from PyQt5.QtCore import *
            from PyQt5.QtGui import *

            gui_runtime = 'PyQt5'
        except ImportError:
            try:
                from PySide2.QtGui import *
                from PySide2.QtCore import *
                from PySide2.QtWidgets import *

                gui_runtime = 'PySide2'
            except ImportError:
                from PySide.QtGui import *
                from PySide.QtCore import *

                gui_runtime = 'PySide'
from cpform.widget.core import Widget
import cpform.docker as docker

LOG = logging.getLogger("mss_cleanup_gui")
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

MSS_MODULE_BASENAME = "maya_secure_system.py"
USERSETUP_BASENAME = "userSetup.py"

RE_IMPORT = re.compile(r"^\s*import\s+maya_secure_system\b")
RE_STARTUP = re.compile(r"^\s*maya_secure_system\.MayaSecureSystem\(\)\.startup\(\)\s*$")

def _ensure_writable(path):
    try:
        st = os.stat(path)
        if not (st.st_mode & stat.S_IWUSR):
            os.chmod(path, st.st_mode | stat.S_IWUSR)
    except Exception as e:
        LOG.debug("chmod failed for %s: %s", path, e)

def sha256sum(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def backup_file(path):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dst = path + ".bak." + stamp
    shutil.copy2(path, dst)
    return dst

def detect_user_script_dirs():
    home = os.path.expanduser("~")
    candidates = []

    # Windows
    if os.name == "nt":
        docs = os.path.join(os.environ.get("USERPROFILE", home), "Documents", "maya")
        candidates.extend(glob.glob(os.path.join(docs, "*", "scripts")))
    else:
        mac_root = os.path.join(home, "Library", "Preferences", "Autodesk", "maya")
        candidates.extend(glob.glob(os.path.join(mac_root, "*", "scripts")))
        linux_root = os.path.join(home, "maya")
        candidates.extend(glob.glob(os.path.join(linux_root, "*", "scripts")))

    uniq = []
    for p in candidates:
        if os.path.isdir(p) and p not in uniq:
            uniq.append(p)
    return uniq

def detect_site_packages_dirs():
    dirs = []
    maya_loc = os.environ.get("MAYA_LOCATION")
    if maya_loc:
        patterns = [
            os.path.join(maya_loc, "Python", "Lib", "site-packages"),
            os.path.join(maya_loc, "Python37", "Lib", "site-packages"),
            os.path.join(maya_loc, "lib", "python*", "site-packages"),
        ]
        for pat in patterns:
            dirs.extend([p for p in glob.glob(pat) if os.path.isdir(p)])

    if os.name == "nt":
        roots = ["C:\\Program Files\\Autodesk", "C:\\Program Files (x86)\\Autodesk"]
        for root in roots:
            if os.path.isdir(root):
                dirs.extend([p for p in glob.glob(os.path.join(root, "Maya*", "Python", "Lib", "site-packages")) if os.path.isdir(p)])
                dirs.extend([p for p in glob.glob(os.path.join(root, "Maya*", "Python37", "Lib", "site-packages")) if os.path.isdir(p)])
    else:
        mac_pat = "/Applications/Autodesk/maya*/Maya.app/Contents/Frameworks/Python.framework/Versions/*/lib/python*/site-packages"
        dirs.extend([p for p in glob.glob(mac_pat) if os.path.isdir(p)])
        linux_pat = "/usr/autodesk/maya*/lib/python*/site-packages"
        dirs.extend([p for p in glob.glob(linux_pat) if os.path.isdir(p)])

    uniq = []
    for p in dirs:
        if p not in uniq:
            uniq.append(p)
    return uniq

def remove_mss_lines_from_userSetup(user_setup_path, apply_changes=False):
    result = {
        "path": user_setup_path,
        "exists": os.path.isfile(user_setup_path),
        "modified": False,
        "backup": None,
        "removed_lines_count": 0,
    }
    if not result["exists"]:
        return result

    encodings = ["utf-8", "utf-8-sig", "cp936", "gbk", "latin-1"]
    data = None
    used_enc = None
    for enc in encodings:
        try:
            with open(user_setup_path, "r", encoding=enc, errors="strict") as f:
                data = f.read()
                used_enc = enc
                break
        except Exception:
            continue
    if data is None:
        with open(user_setup_path, "rb") as f:
            data = f.read().decode("utf-8", "ignore")
        used_enc = "utf-8/ignore"

    lines = data.splitlines(True)
    out_lines = []
    removed = 0
    for ln in lines:
        if RE_IMPORT.search(ln) or RE_STARTUP.search(ln):
            removed += 1
            continue
        out_lines.append(ln)

    if removed > 0 and apply_changes:
        try:
            _ensure_writable(user_setup_path)
            backup = backup_file(user_setup_path)
            result["backup"] = backup
            with open(user_setup_path, "w", encoding=used_enc, errors="ignore") as f:
                f.writelines(out_lines)
            result["modified"] = True
            result["removed_lines_count"] = removed
            LOG.info("Cleaned userSetup.py at %s (removed %d lines)", user_setup_path, removed)
        except Exception as e:
            LOG.warning("Failed to modify %s: %s", user_setup_path, e)
    else:
        result["removed_lines_count"] = removed
        if removed > 0:
            LOG.info("[dry-run] Would remove %d lines from %s", removed, user_setup_path)
    return result

def delete_module_at(path, apply_changes=False):
    deleted = []
    errors = []
    candidates = []
    candidates.append(os.path.join(path, MSS_MODULE_BASENAME))
    pycache = os.path.join(path, "__pycache__")
    if os.path.isdir(pycache):
        candidates.extend(glob.glob(os.path.join(pycache, "maya_secure_system*.pyc")))

    for c in candidates:
        if os.path.exists(c):
            if apply_changes:
                try:
                    _ensure_writable(c)
                    os.remove(c)
                    deleted.append(c)
                    LOG.info("Deleted %s", c)
                except Exception as e:
                    errors.append((c, str(e)))
                    LOG.warning("Failed to delete %s: %s", c, e)
            else:
                LOG.info("[dry-run] Would delete %s", c)
                deleted.append(c + " (dry-run)")
    return {"base": path, "deleted": deleted, "errors": errors}

def run_cleanup(apply_changes, extra_dirs):
    report = {
        "apply": apply_changes,
        "user_script_dirs": [],
        "site_packages_dirs": [],
        "userSetup_actions": [],
        "module_deletions": [],
    }
    usd = detect_user_script_dirs()
    spd = detect_site_packages_dirs()
    report["user_script_dirs"] = usd
    report["site_packages_dirs"] = spd

    for scripts_dir in usd:
        usp = os.path.join(scripts_dir, USERSETUP_BASENAME)
        result = remove_mss_lines_from_userSetup(usp, apply_changes=apply_changes)
        report["userSetup_actions"].append(result)
        report["module_deletions"].append(delete_module_at(scripts_dir, apply_changes=apply_changes))

    for sp in spd:
        report["module_deletions"].append(delete_module_at(sp, apply_changes=apply_changes))

    for ed in extra_dirs:
        if os.path.isdir(ed):
            report["module_deletions"].append(delete_module_at(ed, apply_changes=apply_changes))

    total_removed = sum(a.get("removed_lines_count", 0) for a in report["userSetup_actions"])
    total_deleted = sum(len(m.get("deleted", [])) for m in report["module_deletions"])
    warnings.warn("cleanup summary: removed_lines={} deleted_files={} apply={}".format(total_removed, total_deleted, apply_changes))

    # Write JSON next to script dir (or current)
    out = os.path.abspath("cleanup_maya_persistence_report.json")
    try:
        with open(out, "w", encoding="utf-8") as f:
            import json
            json.dump(report, f, ensure_ascii=False, indent=2)
        LOG.warning("Report written to %s", out)
    except Exception as e:
        LOG.warning("Failed to write report: %s", e)
    return report

class CleanupWidget(Widget):
    def __init__(self, parent=None):
        super(CleanupWidget, self).__init__(parent)

        self.apply_checkbox = QCheckBox("实际修改（默认仅演练）")
        self.apply_checkbox.setChecked(False)

        self.extra_dir_edit = QLineEdit()
        self.extra_add_btn = QPushButton("添加目录")
        self.extra_list = QListWidget()
        self.extra_del_btn = QPushButton("移除所选")

        self.find_btn = QPushButton("预览目标路径")
        self.run_btn = QPushButton("执行")
        self.close_btn = QPushButton("关闭")

        self.log_edit = QPlainTextEdit()
        self.log_edit.setReadOnly(True)

        grid = QGridLayout()
        grid.addWidget(self.apply_checkbox, 0, 0, 1, 3)

        grid.addWidget(QLabel("额外 site-packages/script 目录（可选）："), 1, 0, 1, 3)
        grid.addWidget(self.extra_dir_edit, 2, 0, 1, 2)
        grid.addWidget(self.extra_add_btn, 2, 2, 1, 1)
        grid.addWidget(self.extra_list, 3, 0, 1, 2)
        grid.addWidget(self.extra_del_btn, 3, 2, 1, 1)

        grid.addWidget(self.find_btn, 4, 0, 1, 1)
        grid.addWidget(self.run_btn, 4, 1, 1, 1)
        grid.addWidget(self.close_btn, 4, 2, 1, 1)

        grid.addWidget(QLabel("日志 / 输出："), 5, 0, 1, 3)
        grid.addWidget(self.log_edit, 6, 0, 1, 3)

        self.setLayout(grid)

        self.extra_add_btn.clicked.connect(self.add_dir)
        self.extra_del_btn.clicked.connect(self.del_dir)
        self.find_btn.clicked.connect(self.preview_targets)
        self.run_btn.clicked.connect(self.execute_cleanup)

    def append_log(self, msg):
        cur = self.log_edit.toPlainText()
        cur += msg + "\n"
        self.log_edit.setPlainText(cur)
        self.log_edit.verticalScrollBar().setValue(self.log_edit.verticalScrollBar().maximum())

    def add_dir(self):
        dlg = QFileDialog(self, "选择目录")
        dlg.setFileMode(QFileDialog.Directory)
        if dlg.exec_():
            paths = dlg.selectedFiles()
            for p in paths:
                if os.path.isdir(p):
                    self.extra_list.addItem(p)

    def del_dir(self):
        for item in self.extra_list.selectedItems():
            row = self.extra_list.row(item)
            self.extra_list.takeItem(row)

    def preview_targets(self):
        usd = detect_user_script_dirs()
        spd = detect_site_packages_dirs()
        self.append_log("用户脚本目录：{}".format(len(usd)))
        for p in usd:
            self.append_log(" - {}".format(p))
        self.append_log("site-packages 目录：{}".format(len(spd)))
        for p in spd:
            self.append_log(" - {}".format(p))

    def execute_cleanup(self):
        extras = []
        for i in range(self.extra_list.count()):
            extras.append(self.extra_list.item(i).text())
        report = run_cleanup(self.apply_checkbox.isChecked(), extras)
        self.append_log("执行完成。报告文件：cleanup_maya_persistence_report.json")
        # 简要摘要
        total_removed = sum(a.get("removed_lines_count", 0) for a in report.get("userSetup_actions", []))
        total_deleted = sum(len(m.get("deleted", [])) for m in report.get("module_deletions", []))
        self.append_log("已移除行：{}，已删除文件：{}".format(total_removed, total_deleted))

def show():
    docker.default_docker(
        form=CleanupWidget(),
        name='VirusKiller_251022_cleanup_maya_persistence_gui',
        title='VirusKiller Maya修复工具',
    )
