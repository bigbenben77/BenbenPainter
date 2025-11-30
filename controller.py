# controller.py
from PyQt6.QtCore import QObject, pyqtSignal, QTimer
from PyQt6.QtGui import QColor, QPixmap, QPainter, QPen, QBrush
from PyQt6.QtWidgets import QMessageBox, QFileDialog, QInputDialog
from image_processor import ImageProcessor
from tool_system import ToolManager
from PyQt6.QtGui import QImage

class Controller(QObject):
    status_updated = pyqtSignal(str)

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.image_processor = ImageProcessor()
        self.tool_manager = ToolManager(self)

        # 当前图像状态
        self.current_image = None
        self.image_path = None
        self.is_modified = False

        # 工具相关状态
        self.current_tool = None
        self.brush_start_pos = None
        # 将 temp_pixmap 移到这里，作为控制器的属性
        self.temp_pixmap = None
        # Canvas 引用，由 Canvas 初始化时设置
        self.canvas = None

    def connect_signals(self):
        """在UI组件都创建好后，连接信号"""
        # 连接工具面板信号
        self.main_window.tool_panel.tool_selected.connect(self.on_tool_selected)

        # 连接属性面板信号
        self.main_window.property_panel.size_changed.connect(self.on_size_changed)
        self.main_window.property_panel.opacity_changed.connect(self.on_opacity_changed)
        self.main_window.property_panel.foreground_color_changed.connect(self.on_fg_color_changed)
        self.main_window.property_panel.background_color_changed.connect(self.on_bg_color_changed)
        self.main_window.property_panel.brightness_changed.connect(self.on_brightness_changed)
        self.main_window.property_panel.contrast_changed.connect(self.on_contrast_changed)
        self.main_window.property_panel.saturation_changed.connect(self.on_saturation_changed)

        # 连接图层面板信号
        self.main_window.layer_panel.layer_added.connect(self.on_layer_added)
        self.main_window.layer_panel.layer_removed.connect(self.on_layer_removed)
        self.main_window.layer_panel.layer_toggled.connect(self.on_layer_toggled)

        # 画布的信号已经在 Canvas 类内部通过调用控制器方法连接，无需在此连接

    # ===================== 新增：供 Canvas 获取图像的方法 =====================
    def get_current_image(self):
        """供 Canvas 获取当前图像进行绘制"""
        return self.current_image

    # ===================== 工具相关方法 =====================
    def on_tool_selected(self, tool_id: str):
        """工具被选中"""
        self.current_tool = tool_id
        self.tool_manager.set_active_tool(tool_id)
        self.status_updated.emit(f"已切换到工具: {tool_id}")

    def start_brush(self, pos):
        """开始画笔"""
        self.brush_start_pos = pos
        self.status_updated.emit("正在绘制...")

    def continue_brush(self, pos):
        """继续画笔"""
        if self.current_image and self.brush_start_pos:
            painter = QPainter(self.current_image)
            pen = QPen(self.get_current_fg_color(), self.get_current_size())
            pen.setOpacity(self.get_current_opacity() / 100.0)
            painter.setPen(pen)
            painter.drawLine(self.brush_start_pos, pos)
            self.brush_start_pos = pos
            # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
            canvas_instance = getattr(self, 'canvas', None)
            if canvas_instance:
                canvas_instance.update()
            self.is_modified = True

    def end_brush(self):
        """结束画笔"""
        self.brush_start_pos = None
        self.status_updated.emit("绘制完成")

    def start_eraser(self, pos):
        """开始橡皮擦"""
        self.brush_start_pos = pos
        self.status_updated.emit("正在擦除...")

    def continue_eraser(self, pos):
        """继续橡皮擦"""
        if self.current_image and self.brush_start_pos:
            painter = QPainter(self.current_image)
            pen = QPen(self.get_current_bg_color(), self.get_current_size())
            pen.setOpacity(self.get_current_opacity() / 100.0)
            painter.setPen(pen)
            painter.drawLine(self.brush_start_pos, pos)
            self.brush_start_pos = pos
            # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
            canvas_instance = getattr(self, 'canvas', None)
            if canvas_instance:
                canvas_instance.update()
            self.is_modified = True

    def end_eraser(self):
        """结束橡皮擦"""
        self.brush_start_pos = None
        self.status_updated.emit("擦除完成")

    def draw_temp_line(self, start, end):
        """绘制临时线条（预览）"""
        if not self.current_image:
            return
        # 创建临时图像用于预览
        self.temp_pixmap = QPixmap(self.current_image.size())
        self.temp_pixmap.convertFromImage(self.current_image)
        painter = QPainter(self.temp_pixmap)
        pen = QPen(self.get_current_fg_color(), self.get_current_size())
        pen.setOpacity(self.get_current_opacity() / 100.0)
        painter.setPen(pen)
        painter.drawLine(start, end)
        painter.end()
        # 触发画布重绘以显示临时线条 - 使用 Controller 持有的 Canvas 引用
        canvas_instance = getattr(self, 'canvas', None)
        if canvas_instance:
            canvas_instance.update()

    def draw_line(self, start, end):
        """绘制最终线条"""
        if self.current_image:
            painter = QPainter(self.current_image)
            pen = QPen(self.get_current_fg_color(), self.get_current_size())
            pen.setOpacity(self.get_current_opacity() / 100.0)
            painter.setPen(pen)
            painter.drawLine(start, end)
            painter.end()
            # 清除临时线条
            self.temp_pixmap = None
            # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
            canvas_instance = getattr(self, 'canvas', None)
            if canvas_instance:
                canvas_instance.update()
            self.is_modified = True

    # ===================== 图像处理方法 =====================
    def apply_filter(self, filter_name: str):
        """应用滤镜"""
        if not self.current_image:
            return

        try:
            if filter_name == "高斯模糊":
                self.current_image = self.image_processor.apply_gaussian_blur(self.current_image)
            elif filter_name == "运动模糊":
                self.current_image = self.image_processor.apply_motion_blur(self.current_image)
            elif filter_name == "锐化":
                self.current_image = self.image_processor.apply_sharpen(self.current_image)
            elif filter_name == "浮雕":
                self.current_image = self.image_processor.apply_emboss(self.current_image)
            elif filter_name == "马赛克":
                self.current_image = self.image_processor.apply_mosaic(self.current_image)

            # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
            canvas_instance = getattr(self, 'canvas', None)
            if canvas_instance:
                canvas_instance.update()
            self.is_modified = True
            self.status_updated.emit(f"已应用滤镜: {filter_name}")
        except Exception as e:
            QMessageBox.critical(self.main_window, "错误", f"应用滤镜失败: {str(e)}")

    def on_brightness_changed(self, value: int):
        """调整亮度"""
        if self.current_image:
            self.current_image = self.image_processor.apply_brightness(self.current_image, value)
            # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
            canvas_instance = getattr(self, 'canvas', None)
            if canvas_instance:
                canvas_instance.update()
            self.is_modified = True

    def on_contrast_changed(self, value: int):
        """调整对比度"""
        if self.current_image:
            self.current_image = self.image_processor.apply_contrast(self.current_image, value)
            # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
            canvas_instance = getattr(self, 'canvas', None)
            if canvas_instance:
                canvas_instance.update()
            self.is_modified = True

    def on_saturation_changed(self, value: int):
        """调整饱和度"""
        if self.current_image:
            self.current_image = self.image_processor.apply_saturation(self.current_image, value)
            # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
            canvas_instance = getattr(self, 'canvas', None)
            if canvas_instance:
                canvas_instance.update()
            self.is_modified = True

    # ===================== 文件操作 =====================
    def new_file(self):
        """新建文件"""
        if self.is_modified:
            reply = QMessageBox.question(
                self.main_window, '保存更改',
                "当前图像已修改，是否保存？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.save_file()
            elif reply == QMessageBox.StandardButton.Cancel:
                return

        width, height = 800, 600
        self.current_image = self.image_processor.create_new_image(width, height)
        self.image_path = None
        self.is_modified = False
        # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
        canvas_instance = getattr(self, 'canvas', None)
        if canvas_instance:
            canvas_instance.update()
        self.status_updated.emit(f"新建 {width}x{height} 画布")

    def open_file(self):
        """打开文件"""
        if self.is_modified:
            reply = QMessageBox.question(
                self.main_window, '保存更改',
                "当前图像已修改，是否保存？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.save_file()
            elif reply == QMessageBox.StandardButton.Cancel:
                return

        file_path, _ = QFileDialog.getOpenFileName(
            self.main_window, "打开图像", "", "图像文件 (*.png *.jpg *.bmp *.gif)"
        )
        if file_path:
            image = QImage(file_path)
            if image.isNull():
                QMessageBox.critical(self.main_window, "错误", "无法打开图像文件")
                return
            self.current_image = image.convertToFormat(QImage.Format.Format_RGB32)
            self.image_path = file_path
            self.is_modified = False
            # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
            canvas_instance = getattr(self, 'canvas', None)
            if canvas_instance:
                canvas_instance.update()
            self.status_updated.emit(f"已打开: {file_path}")

    def save_file(self):
        """保存文件"""
        if not self.current_image:
            return

        if not self.image_path:
            self.save_file_as()
        else:
            success = self.current_image.save(self.image_path)
            if success:
                self.is_modified = False
                self.status_updated.emit(f"已保存: {self.image_path}")
            else:
                QMessageBox.critical(self.main_window, "错误", "保存失败")

    def save_file_as(self):
        """另存为"""
        if not self.current_image:
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self.main_window, "另存为", "", "PNG 文件 (*.png);;JPG 文件 (*.jpg);;BMP 文件 (*.bmp)"
        )
        if file_path:
            success = self.current_image.save(file_path)
            if success:
                self.image_path = file_path
                self.is_modified = False
                self.status_updated.emit(f"已保存为: {file_path}")
            else:
                QMessageBox.critical(self.main_window, "错误", "保存失败")

    def exit_app(self):
        """退出应用"""
        if self.is_modified:
            reply = QMessageBox.question(
                self.main_window, '保存更改',
                "当前图像已修改，是否保存？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.save_file()
            elif reply == QMessageBox.StandardButton.Cancel:
                return

        self.main_window.close()

    # ===================== 视图操作 =====================
    def zoom_in(self):
        self.status_updated.emit("放大视图")

    def zoom_out(self):
        self.status_updated.emit("缩小视图")

    def reset_zoom(self):
        self.status_updated.emit("重置缩放")

    # ===================== 其他辅助方法 =====================
    def get_current_size(self) -> int:
        """获取当前画笔大小"""
        # 修正：在 MDI 模式下，属性面板属于主窗口，所以从主窗口获取
        return self.main_window.property_panel.size_slider.value()

    def get_current_opacity(self) -> int:
        """获取当前不透明度"""
        # 修正：在 MDI 模式下，属性面板属于主窗口，所以从主窗口获取
        return self.main_window.property_panel.opacity_slider.value()

    def get_current_fg_color(self) -> QColor:
        """获取当前前景色"""
        # 从主窗口属性面板获取当前显示的颜色
        color_str = self.main_window.property_panel.fg_button.styleSheet().split(":")[-1].strip(";")
        return QColor(color_str)

    def get_current_bg_color(self) -> QColor:
        """获取当前背景色"""
        color_str = self.main_window.property_panel.bg_button.styleSheet().split(":")[-1].strip(";")
        return QColor(color_str)

    # ===================== 画布事件处理方法 (供 Canvas 调用) =====================
    def on_canvas_mouse_press(self, event):
        """画布鼠标按下"""
        if self.current_tool and self.tool_manager.get_tool(self.current_tool):
            self.tool_manager.get_tool(self.current_tool).mouse_press(event)

    def on_canvas_mouse_move(self, event):
        """画布鼠标移动"""
        if self.current_tool and self.tool_manager.get_tool(self.current_tool):
            self.tool_manager.get_tool(self.current_tool).mouse_move(event)

    def on_canvas_mouse_release(self, event):
        """画布鼠标释放"""
        if self.current_tool and self.tool_manager.get_tool(self.current_tool):
            self.tool_manager.get_tool(self.current_tool).mouse_release(event)

    def on_canvas_resize(self, event):
        """画布尺寸改变"""
        # 使用 Controller 自身持有的 canvas 引用，而不是 main_window.canvas
        canvas_instance = getattr(self, 'canvas', None)
        if canvas_instance and not self.current_image:
            # 如果没有图像，创建一个默认大小的图像
            size = canvas_instance.size()
            self.current_image = self.image_processor.create_new_image(size.width(), size.height())
            # 触发画布重绘 - 使用 Controller 持有的 Canvas 引用
            canvas_instance.update()

    def on_text_tool_selected(self):
        """文字工具被选中"""
        self.status_updated.emit("文字工具暂未实现")

    def on_layer_added(self, name: str):
        """图层添加"""
        self.status_updated.emit(f"已添加图层: {name}")

    def on_layer_removed(self, index: int):
        """图层移除"""
        self.status_updated.emit(f"已移除图层: {index}")

    def on_layer_toggled(self, index: int, visible: bool):
        """图层可见性切换"""
        self.status_updated.emit(f"图层 {index} {'显示' if visible else '隐藏'}")

    # ===================== 属性面板事件处理方法 (供 PropertyPanel 信号调用) =====================
    def on_size_changed(self, value: int):
        """画笔大小改变 (属性面板信号调用)"""
        self.status_updated.emit(f"画笔大小已设置为: {value}")

    def on_opacity_changed(self, value: int):
        """不透明度改变 (属性面板信号调用)"""
        self.status_updated.emit(f"不透明度已设置为: {value}%")

    def on_fg_color_changed(self, color: QColor):
        """前景色改变 (属性面板信号调用)"""
        self.status_updated.emit(f"前景色已设置为: {color.name()}")

    def on_bg_color_changed(self, color: QColor):
        """背景色改变 (属性面板信号调用)"""
        self.status_updated.emit(f"背景色已设置为: {color.name()}")

    def undo(self):
        self.status_updated.emit("撤销功能暂未实现")

    def redo(self):
        self.status_updated.emit("重做功能暂未实现")

    def cut(self):
        self.status_updated.emit("剪切功能暂未实现")

    def copy(self):
        self.status_updated.emit("复制功能暂未实现")

    def paste(self):
        self.status_updated.emit("粘贴功能暂未实现")

    def about(self):
        QMessageBox.information(self.main_window, "关于", """笨笨画图 - 旗舰版 v3.0
作者: AI助手""")
