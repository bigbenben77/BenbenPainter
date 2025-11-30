# main_window.py
from PyQt6.QtWidgets import (
    QMainWindow, QVBoxLayout, QWidget, QToolBar, QLabel, QStatusBar,
    QMdiArea, QMdiSubWindow, QMessageBox, QDockWidget, QStyle
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QIcon, QPixmap, QKeySequence, QFont
from ui_components import ToolPanel, Canvas, PropertyPanel, LayerPanel, DARK_THEME_STYLE
from menu_system import MenuBar
from controller import Controller

# --- 辅助函数：创建占位符图标 ---
def create_placeholder_icon(text, color=Qt.GlobalColor.lightGray):
    """创建一个简单的占位符图标，显示文本"""
    pixmap = QPixmap(24, 24)
    pixmap.fill(color)
    return QIcon(pixmap)

class MainWindow(QMainWindow):
    def __init__(self, controller_instance=None):
        super().__init__()
        self.setWindowTitle("笨笨画图 - 旗舰版 v3.0 - MDI")
        self.setGeometry(100, 100, 1400, 900)

        # 应用深色主题样式表到主窗口
        self.setStyleSheet(DARK_THEME_STYLE)

        # --- MDI Area 初始化 ---
        self.mdi_area = QMdiArea()
        self.mdi_area.setViewMode(QMdiArea.ViewMode.TabbedView)
        self.mdi_area.setDocumentMode(True)
        self.mdi_area.setTabsClosable(True)
        self.mdi_area.setTabsMovable(True)
        # --- 调整标签页字体大小 ---
        tab_font = QFont()
        tab_font.setPointSize(8)
        self.mdi_area.setStyleSheet(f"""
            QMdiArea::tab-bar {{
                font: {tab_font.pointSize()}pt "{tab_font.family()}";
            }}
        """)
        self.setCentralWidget(self.mdi_area)

        # 初始化控制器实例
        if controller_instance is None:
            self.controller = Controller(self)
        else:
            self.controller = controller_instance

        # 创建菜单栏
        self.menu_bar = MenuBar(self.controller)
        self.setMenuBar(self.menu_bar)

        # 创建状态栏
        self.status_bar = self.statusBar()
        self.status_bar.showMessage("就绪")
        # 添加额外的状态栏标签
        self.coords_label = QLabel("X: 0, Y: 0")
        self.zoom_label = QLabel("缩放: 100%")
        self.status_bar.addPermanentWidget(self.coords_label)
        self.status_bar.addPermanentWidget(self.zoom_label)

        # 创建顶部工具栏
        self.top_toolbar = QToolBar("主工具栏")
        self.top_toolbar.setMovable(False)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.top_toolbar)
        self.init_top_toolbar()

        # --- 左侧工具栏 ---
        self.tool_panel = ToolPanel(self.controller)
        self.left_dock = QDockWidget("工具", self)
        self.left_dock.setWidget(self.tool_panel)
        self.left_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.left_dock)

        # --- 修改：右侧属性/图层面板布局 ---
        right_panel_container = QWidget()
        right_panel_layout = QVBoxLayout(right_panel_container)
        right_panel_layout.setContentsMargins(0, 0, 0, 0)
        right_panel_layout.setSpacing(2)

        # 初始化面板
        self.property_panel = PropertyPanel(self.controller)
        self.layer_panel = LayerPanel(self.controller)

        # 将面板添加到垂直布局中
        right_panel_layout.addWidget(self.property_panel)
        right_panel_layout.addWidget(self.layer_panel)
        # 设置拉伸因子
        right_panel_layout.setStretch(0, 3)
        right_panel_layout.setStretch(1, 1)

        # 创建右侧停靠部件并设置其内容
        self.right_dock = QDockWidget("面板", self)
        self.right_dock.setWidget(right_panel_container)
        self.right_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.right_dock)
        # --- 修改结束 ---

        # 连接控制器信号以更新状态栏
        self.controller.status_updated.connect(self.update_status_bar)

        # --- 连接 MDI Area 信号 ---
        self.mdi_area.subWindowActivated.connect(self.on_subwindow_activated)

        # 创建第一个文档
        self.create_new_document()

    def init_top_toolbar(self):
        """初始化顶部工具栏 - 精简核心功能"""
        # --- 文件操作 ---
        new_action = QAction(QIcon.fromTheme("document-new", create_placeholder_icon("N")), "新建", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self.create_new_document)
        self.top_toolbar.addAction(new_action)

        open_action = QAction(QIcon.fromTheme("document-open", create_placeholder_icon("O")), "打开", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self.controller.open_file)
        self.top_toolbar.addAction(open_action)

        save_action = QAction(QIcon.fromTheme("document-save", create_placeholder_icon("S")), "保存", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self.save_current_document)
        self.top_toolbar.addAction(save_action)

        # 分隔符
        self.top_toolbar.addSeparator()

        # --- 编辑操作 ---
        undo_action = QAction(QIcon.fromTheme("edit-undo", create_placeholder_icon("U")), "撤销", self)
        undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        undo_action.triggered.connect(self.controller.undo)
        self.top_toolbar.addAction(undo_action)

        redo_action = QAction(QIcon.fromTheme("edit-redo", create_placeholder_icon("R")), "重做", self)
        redo_action.setShortcut(QKeySequence.StandardKey.Redo)
        redo_action.triggered.connect(self.controller.redo)
        self.top_toolbar.addAction(redo_action)

        # 分隔符
        self.top_toolbar.addSeparator()

        # --- 视图操作 ---
        zoom_in_action = QAction(QIcon.fromTheme("zoom-in", create_placeholder_icon("Z+")), "放大", self)
        zoom_in_action.setShortcut(QKeySequence.StandardKey.ZoomIn)
        zoom_in_action.triggered.connect(self.controller.zoom_in)
        self.top_toolbar.addAction(zoom_in_action)

        zoom_out_action = QAction(QIcon.fromTheme("zoom-out", create_placeholder_icon("Z-")), "缩小", self)
        zoom_out_action.setShortcut(QKeySequence.StandardKey.ZoomOut)
        zoom_out_action.triggered.connect(self.controller.zoom_out)
        self.top_toolbar.addAction(zoom_out_action)

        reset_zoom_action = QAction(QIcon.fromTheme("zoom-original", create_placeholder_icon("Z0")), "实际大小", self)
        reset_zoom_action.setShortcut("Ctrl+0")
        reset_zoom_action.triggered.connect(self.controller.reset_zoom)
        self.top_toolbar.addAction(reset_zoom_action)

        # 分隔符
        self.top_toolbar.addSeparator()

        # --- 滤镜操作 ---
        blur_action = QAction(QIcon.fromTheme("filter-blur", create_placeholder_icon("B")), "高斯模糊", self)
        blur_action.triggered.connect(lambda: self.controller.apply_filter("高斯模糊"))
        self.top_toolbar.addAction(blur_action)

        sharpen_action = QAction(QIcon.fromTheme("filter-sharpen", create_placeholder_icon("Sh")), "锐化", self)
        sharpen_action.triggered.connect(lambda: self.controller.apply_filter("锐化"))
        self.top_toolbar.addAction(sharpen_action)

    def create_new_document(self):
        """创建一个新的文档子窗口"""
        doc_controller = Controller(self)
        canvas = Canvas(doc_controller)
        sub_window = QMdiSubWindow()
        sub_window.setWidget(canvas)
        sub_window.setWindowTitle("未命名")
        sub_window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        self.mdi_area.addSubWindow(sub_window)
        sub_window.show()

        sub_window.canvas = canvas
        sub_window.controller = doc_controller

        doc_controller.connect_signals()
        doc_controller.status_updated.connect(self.update_status_bar)

        self.mdi_area.setActiveSubWindow(sub_window)

    def save_current_document(self):
        """保存当前活动的文档"""
        active_sub_window = self.mdi_area.activeSubWindow()
        if active_sub_window and hasattr(active_sub_window, 'controller'):
            active_sub_window.controller.save_file()
            if active_sub_window.controller.image_path:
                base_name = active_sub_window.controller.image_path.split('/')[-1]
                active_sub_window.setWindowTitle(base_name)

    def on_subwindow_activated(self, sub_window):
        """当子窗口被激活时调用"""
        if sub_window and hasattr(sub_window, 'controller'):
            self.controller = sub_window.controller
            self.tool_panel.controller = self.controller
            # 移除对属于主窗口的面板控制器的更新
            # self.property_panel.controller = self.controller
            # self.layer_panel.controller = self.controller
            self.status_bar.showMessage(f"已激活: {sub_window.windowTitle()}")
        else:
            self.status_bar.showMessage("无活动文档")

    def update_status_bar(self, message: str):
        self.status_bar.showMessage(message)

    def update_coords_label(self, x: int, y: int):
        self.coords_label.setText(f"X: {x}, Y: {y}")

    def update_zoom_label(self, zoom_factor: float):
        self.zoom_label.setText(f"缩放: {zoom_factor*100:.0f}%")

