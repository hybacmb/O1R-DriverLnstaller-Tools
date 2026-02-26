import sys
import os
import ctypes
import subprocess
import shutil
import winreg
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QCheckBox, QPushButton, QStackedWidget, QTextEdit)
from PyQt5.QtGui import QPixmap, QFont, QLinearGradient, QColor, QPalette, QBrush
from PyQt5.QtCore import Qt

# -------------------- 资源路径处理（兼容 PyInstaller） --------------------
def resource_path(relative_path):
    """获取资源的绝对路径，兼容开发环境和 PyInstaller 打包后"""
    try:
        # PyInstaller 创建临时文件夹，将路径存储在 _MEIPASS 中
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# -------------------- 管理员权限自提升 --------------------
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

if not is_admin():
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
    sys.exit()

# -------------------- 工具函数 --------------------
def copy_adb_folder(src_folder):
    """
    将源文件夹（file\ADB-SDK）复制到 C:\Program Files\CP\ADB-SDK，
    返回 platform-tools 的完整路径。
    如果目标已存在，则先删除再复制，确保完整覆盖。
    """
    dest_root = r'C:\Program Files\CP'
    dest_folder = os.path.join(dest_root, 'ADB-SDK')
    # 确保目标根目录存在
    os.makedirs(dest_root, exist_ok=True)
    # 如果目标文件夹已存在，删除它（避免复制冲突）
    if os.path.exists(dest_folder):
        shutil.rmtree(dest_folder)
    # 复制整个文件夹
    shutil.copytree(src_folder, dest_folder)
    platform_tools = os.path.join(dest_folder, 'platform-tools')
    if not os.path.isdir(platform_tools):
        raise Exception('复制后的 ADB-SDK 文件夹中未找到 platform-tools 子目录')
    return platform_tools

def add_to_path(folder):
    """将文件夹路径永久添加到系统 PATH 环境变量"""
    key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                         r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment',
                         0, winreg.KEY_ALL_ACCESS)
    try:
        path, _ = winreg.QueryValueEx(key, 'PATH')
        if folder.lower() not in path.lower().split(';'):
            new_path = path + ';' + folder
            winreg.SetValueEx(key, 'PATH', 0, winreg.REG_EXPAND_SZ, new_path)
            # 广播环境变量变化，使新程序生效
            HWND_BROADCAST = 0xFFFF
            WM_SETTINGCHANGE = 0x001A
            SMTO_ABORTIFHUNG = 0x0002
            ctypes.windll.user32.SendMessageTimeoutW(HWND_BROADCAST, WM_SETTINGCHANGE,
                                                     0, 'Environment', SMTO_ABORTIFHUNG, 5000, None)
    finally:
        key.Close()

# -------------------- 主窗口 --------------------
class Installer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('欧加真刷机环境配置')
        self.setFixedSize(850, 600)

        # 设置全局字体
        font = QFont('Microsoft YaHei', 9)
        QApplication.setFont(font)

        # 设置窗口背景（深色）
        self.setStyleSheet("""
            QMainWindow {
                background-color: #0f1419;
            }
            QWidget {
                background-color: transparent;
                color: #e0e0e0;
            }
        """)

        # 添加背景渐变
        palette = self.palette()
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0, QColor(15, 20, 25))
        gradient.setColorAt(0.5, QColor(20, 25, 35))
        palette.setBrush(QPalette.Window, QBrush(gradient))
        self.setPalette(palette)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        layout = QVBoxLayout(self.central_widget)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)

        # 头部区域
        header = self.create_header()
        layout.addWidget(header)

        # 堆叠页面
        self.stacked = QStackedWidget()
        self.stacked.setStyleSheet("""
            QStackedWidget {
                background: rgba(16, 24, 40, 0.7);
                border-radius: 16px;
                border: 1px solid rgba(41, 98, 255, 0.1);
                padding: 20px;
            }
        """)
        layout.addWidget(self.stacked)

        # 创建三个页面
        self.page1 = self.create_page1()
        self.stacked.addWidget(self.page1)

        self.page2 = self.create_page2()
        self.stacked.addWidget(self.page2)

        self.page3 = self.create_page3()
        self.stacked.addWidget(self.page3)

        self.stacked.setCurrentIndex(0)

        # 底部导航按钮区域（右对齐）
        nav_layout = QHBoxLayout()
        nav_layout.addStretch()

        self.btn_prev = QPushButton('← 上一步')
        self.btn_prev.setVisible(False)
        self.btn_prev.setCursor(Qt.PointingHandCursor)

        self.btn_next = QPushButton('下一步 →')
        self.btn_next.setCursor(Qt.PointingHandCursor)

        self.btn_finish = QPushButton('结束')
        self.btn_finish.setVisible(False)
        self.btn_finish.setCursor(Qt.PointingHandCursor)

        nav_layout.addWidget(self.btn_prev)
        nav_layout.addWidget(self.btn_next)
        nav_layout.addWidget(self.btn_finish)
        layout.addLayout(nav_layout)

        self.apply_button_styles()

        self.btn_next.clicked.connect(self.on_next)
        self.btn_prev.clicked.connect(self.on_prev)
        self.btn_finish.clicked.connect(self.close)

        self.install_items = []
        self.current_index = 0

    def apply_button_styles(self):
        button_style = """
            QPushButton {
                background: rgba(20, 30, 48, 0.8);
                border: 1px solid rgba(41, 98, 255, 0.2);
                border-radius: 8px;
                color: #e0e0e0;
                padding: 10px 25px;
                font-weight: 500;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background: rgba(41, 98, 255, 0.2);
                border-color: rgba(41, 98, 255, 0.4);
                color: #ffffff;
                transform: translateY(-2px);
            }
            QPushButton:pressed {
                background: rgba(41, 98, 255, 0.3);
            }
            QPushButton:disabled {
                background: rgba(60, 60, 70, 0.5);
                border-color: rgba(100, 100, 120, 0.2);
                color: #808080;
            }
        """
        self.btn_prev.setStyleSheet(button_style)
        self.btn_next.setStyleSheet(button_style)
        self.btn_finish.setStyleSheet(button_style)

    def create_header(self):
        """创建头部（渐变标题和标语）"""
        header = QWidget()
        header.setFixedHeight(120)
        header.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(16,24,40,0.9), stop:1 rgba(12,18,32,0.95));
                border-radius: 16px;
                border: 1px solid rgba(41,98,255,0.1);
            }
        """)
        layout = QVBoxLayout(header)
        layout.setSpacing(5)

        title = QLabel('欧加真刷机环境配置')
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("""
            font-size: 32px;
            font-weight: 700;
            background: linear-gradient(90deg, #2962ff, #8a2be2);
            -webkit-text-fill-color: transparent;
            -webkit-background-clip: text;
            background-clip: text;
        """)
        layout.addWidget(title)

        subtitle = QLabel('OnePlus Flashing Environment Setup')
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #a0a0c0; font-size: 14px;")
        layout.addWidget(subtitle)

        return header

    def create_page1(self):
        """欢迎页：文字 + 赞赏码（文字调大到16px）"""
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setSpacing(30)

        # 左侧文字区域
        text_widget = QWidget()
        text_widget.setStyleSheet("""
            background: rgba(20,30,48,0.6);
            border-radius: 12px;
            padding: 20px;
            border: 1px solid rgba(41,98,255,0.2);
        """)
        text_layout = QVBoxLayout(text_widget)
        text = QLabel(
            '本软件是由Germ杆菌开发的欧加真刷机环境配置软件。\n'
            '如果本软件对您有帮助的话，可以关注我(B站: germ杆菌)。\n'
            '如果觉得我做得好的话可以扫描右侧赞赏码以表示您对我的支持。'
        )
        text.setWordWrap(True)
        # 调大字体：14px -> 16px，行高微调
        text.setStyleSheet("font-size: 16px; line-height: 1.7; color: #d0d0e0;")
        text_layout.addWidget(text)
        layout.addWidget(text_widget, stretch=2)

        # 右侧赞赏码（使用 resource_path 获取图片）
        qr_widget = QWidget()
        qr_widget.setStyleSheet("""
            background: rgba(20,30,48,0.6);
            border-radius: 12px;
            padding: 20px;
            border: 1px solid rgba(41,98,255,0.2);
        """)
        qr_layout = QVBoxLayout(qr_widget)
        qr_label = QLabel()
        pixmap = QPixmap(resource_path('qrcode.png'))
        if not pixmap.isNull():
            qr_label.setPixmap(pixmap.scaled(160, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            qr_label.setText('赞赏码图片缺失')
            qr_label.setStyleSheet("color: #ff6b6b;")
        qr_layout.addWidget(qr_label, alignment=Qt.AlignCenter)
        layout.addWidget(qr_widget, stretch=1)

        return w

    def create_page2(self):
        """选项页：三个复选框（字体调小到14px）"""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(15)

        # 卡片背景
        card = QWidget()
        card.setStyleSheet("""
            background: rgba(20,30,48,0.6);
            border-radius: 12px;
            padding: 30px;
            border: 1px solid rgba(41,98,255,0.2);
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(20)

        # 复选框样式：字体减小到14px，同时保证完整显示
        checkbox_style = """
            QCheckBox {
                font-size: 14px;
                color: #e0e0e0;
                spacing: 10px;
                min-height: 25px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border-radius: 4px;
                border: 2px solid rgba(41,98,255,0.5);
                background: rgba(20,30,48,0.8);
            }
            QCheckBox::indicator:checked {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #2962ff, stop:1 #8a2be2);
                border: 2px solid #8a2be2;
            }
            QCheckBox::indicator:hover {
                border-color: #8a2be2;
            }
        """
        self.chk_qual = QCheckBox('Qualcomm USB Driver')
        self.chk_oppo = QCheckBox('Oppo USB Driver')
        self.chk_adb  = QCheckBox('ADB (Android Debug Bridge)')
        for chk in [self.chk_qual, self.chk_oppo, self.chk_adb]:
            chk.setChecked(True)
            chk.setStyleSheet(checkbox_style)
            card_layout.addWidget(chk)

        layout.addWidget(card)
        layout.addStretch()
        return w

    def create_page3(self):
        """安装页：日志显示 + 手动继续按钮（日志字体调大到15px，按钮字体调大到18px）"""
        w = QWidget()
        layout = QVBoxLayout(w)

        # 日志卡片
        log_card = QWidget()
        log_card.setStyleSheet("""
            background: rgba(20,30,48,0.6);
            border-radius: 12px;
            padding: 20px;
            border: 1px solid rgba(41,98,255,0.2);
        """)
        log_layout = QVBoxLayout(log_card)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setStyleSheet("""
            QTextEdit {
                background: rgba(10,15,25,0.8);
                border: 1px solid rgba(41,98,255,0.3);
                border-radius: 8px;
                color: #b0b0d0;
                font-family: Consolas, monospace;
                font-size: 15px;  /* 13px -> 15px */
                padding: 10px;
            }
        """)
        log_layout.addWidget(self.log)
        layout.addWidget(log_card)

        # 继续按钮（字体增大到18px）
        self.continue_btn = QPushButton('✓ 此步骤已完毕，进行下一步')
        self.continue_btn.setCursor(Qt.PointingHandCursor)
        self.continue_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #2962ff, stop:1 #8a2be2);
                border: none;
                border-radius: 8px;
                color: white;
                padding: 15px;
                font-size: 18px;  /* 16px -> 18px */
                font-weight: bold;
                margin-top: 15px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #3a73ff, stop:1 #9b3bf2);
                transform: translateY(-2px);
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #1a52d0, stop:1 #6a1ab0);
            }
            QPushButton:disabled {
                background: #444455;
                color: #888888;
            }
        """)
        self.continue_btn.clicked.connect(self.do_next_install)
        layout.addWidget(self.continue_btn)

        return w

    # ---------- 页面切换逻辑 ----------
    def on_next(self):
        if self.stacked.currentIndex() == 0:
            self.stacked.setCurrentIndex(1)
            self.btn_prev.setVisible(True)
        elif self.stacked.currentIndex() == 1:
            # 构建安装列表（使用 resource_path 获取 file 目录）
            self.install_items.clear()
            file_dir = resource_path('file')

            if self.chk_qual.isChecked():
                fname = 'Qualcomm_USB_Driver.exe'
                path = os.path.join(file_dir, fname)
                if os.path.isfile(path):
                    self.install_items.append(('Qualcomm USB Driver', path))
                else:
                    self.log.append(f'⚠ 警告：文件 {fname} 不存在，已跳过。')

            if self.chk_oppo.isChecked():
                fname = 'Oppo+USB+Driver.exe'
                path = os.path.join(file_dir, fname)
                if os.path.isfile(path):
                    self.install_items.append(('Oppo USB Driver', path))
                else:
                    self.log.append(f'⚠ 警告：文件 {fname} 不存在，已跳过。')

            if self.chk_adb.isChecked():
                folder = os.path.join(file_dir, 'ADB-SDK')
                if os.path.isdir(folder):
                    self.install_items.append(('ADB', folder))
                else:
                    self.log.append(f'⚠ 警告：文件夹 ADB-SDK 不存在，已跳过。')

            if not self.install_items:
                self.log.append('❌ 没有选择任何有效的组件，请返回重新选择。')
                return

            self.current_index = 0
            self.log.clear()
            self.stacked.setCurrentIndex(2)
            # 进入安装页，隐藏底部导航按钮
            self.btn_next.setVisible(False)
            self.btn_prev.setVisible(False)
            self.start_install()
        else:
            pass

    def on_prev(self):
        if self.stacked.currentIndex() == 1:
            self.stacked.setCurrentIndex(0)
            self.btn_prev.setVisible(False)

    def start_install(self):
        self.log.append('🚀 开始安装流程...\n')
        self.run_current_install()

    def run_current_install(self):
        if self.current_index >= len(self.install_items):
            self.finish_install()
            return

        name, item_path = self.install_items[self.current_index]
        self.log.append(f'▶ 正在安装：{name}')

        if name == 'ADB':
            try:
                self.log.append('  复制 ADB-SDK 文件夹到 C:\\Program Files\\CP ...')
                platform_tools = copy_adb_folder(item_path)  # 此处调用复制函数
                self.log.append(f'  复制完成，位置：{platform_tools}')
                self.log.append('  添加到系统 PATH ...')
                add_to_path(platform_tools)
                self.log.append('  环境变量已更新。\n')
            except Exception as e:
                self.log.append(f'  ❌ 错误：{e}\n')
            self.current_index += 1
            self.run_current_install()
        else:
            subprocess.Popen(item_path, shell=True)
            self.log.append('  安装程序已启动，请手动完成安装。')
            self.log.append('  完成后请点击下方按钮继续。\n')
            self.continue_btn.setEnabled(True)

    def do_next_install(self):
        self.continue_btn.setEnabled(False)
        self.current_index += 1
        self.run_current_install()

    def finish_install(self):
        self.log.append('\n✅ 所有选中的组件安装完成，感谢使用！')
        self.continue_btn.setEnabled(False)
        # 隐藏原有的底部按钮，显示结束按钮（右对齐）
        self.btn_prev.setVisible(False)
        self.btn_next.setVisible(False)
        self.btn_finish.setVisible(True)

# -------------------- 程序入口 --------------------
if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = Installer()
    window.show()
    sys.exit(app.exec_())