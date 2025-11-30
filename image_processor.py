# image_processor.py
from PyQt6.QtGui import QImage, QColor, QPainter, QPen, QBrush, QPixmap
from PyQt6.QtCore import Qt, QRect, QPoint
import numpy as np
from scipy.ndimage import gaussian_filter, convolve
import cv2

class ImageProcessor:
    """图像处理核心类"""
    @staticmethod
    def create_new_image(width: int, height: int, bg_color: QColor = Qt.GlobalColor.white) -> QImage:
        """创建新图像"""
        image = QImage(width, height, QImage.Format.Format_RGB32)
        image.fill(bg_color)
        return image

    @staticmethod
    def apply_brightness(image: QImage, value: int) -> QImage:
        """调整亮度"""
        if value == 0:
            return image.copy()
        img_array = ImageProcessor.qimage_to_numpy(image)
        img_array = np.clip(img_array.astype(np.int16) + value, 0, 255).astype(np.uint8)
        return ImageProcessor.numpy_to_qimage(img_array)

    @staticmethod
    def apply_contrast(image: QImage, value: int) -> QImage:
        """调整对比度"""
        if value == 0:
            return image.copy()
        img_array = ImageProcessor.qimage_to_numpy(image)
        factor = (259 * (value + 255)) / (255 * (259 - value))
        img_array = np.clip((img_array.astype(np.float32) - 128) * factor + 128, 0, 255).astype(np.uint8)
        return ImageProcessor.numpy_to_qimage(img_array)

    @staticmethod
    def apply_saturation(image: QImage, value: int) -> QImage:
        """调整饱和度"""
        if value == 0:
            return image.copy()
        img_array = ImageProcessor.qimage_to_numpy(image)
        # 转换到 HSV
        hsv = cv2.cvtColor(img_array, cv2.COLOR_RGB2HSV)
        # 调整饱和度
        hsv[:, :, 1] = np.clip(hsv[:, :, 1].astype(np.int16) + value, 0, 255).astype(np.uint8)
        # 转回 RGB
        rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
        return ImageProcessor.numpy_to_qimage(rgb)

    @staticmethod
    def apply_gaussian_blur(image: QImage, radius: int = 5) -> QImage:
        """高斯模糊"""
        img_array = ImageProcessor.qimage_to_numpy(image)
        blurred = gaussian_filter(img_array, sigma=radius)
        return ImageProcessor.numpy_to_qimage(blurred.astype(np.uint8))

    @staticmethod
    def apply_motion_blur(image: QImage, kernel_size: int = 15) -> QImage:
        """运动模糊"""
        img_array = ImageProcessor.qimage_to_numpy(image)
        # 创建运动模糊核
        kernel = np.zeros((kernel_size, kernel_size))
        kernel[(kernel_size-1)//2, :] = np.ones(kernel_size)
        kernel = kernel / kernel_size
        # 应用卷积
        blurred = np.zeros_like(img_array)
        for i in range(3):  # R, G, B 通道
            blurred[:, :, i] = convolve(img_array[:, :, i], kernel, mode='constant')
        return ImageProcessor.numpy_to_qimage(blurred.astype(np.uint8))

    @staticmethod
    def apply_sharpen(image: QImage) -> QImage:
        """锐化"""
        img_array = ImageProcessor.qimage_to_numpy(image)
        # 锐化核
        kernel = np.array([[-1, -1, -1],
                           [-1,  9, -1],
                           [-1, -1, -1]])
        sharpened = np.zeros_like(img_array)
        for i in range(3):
            sharpened[:, :, i] = convolve(img_array[:, :, i], kernel, mode='constant')
        return ImageProcessor.numpy_to_qimage(sharpened.astype(np.uint8))

    @staticmethod
    def apply_emboss(image: QImage) -> QImage:
        """浮雕效果"""
        img_array = ImageProcessor.qimage_to_numpy(image)
        # 浮雕核
        kernel = np.array([[-2, -1, 0],
                           [-1, 1, 1],
                           [0, 1, 2]])
        embossed = np.zeros_like(img_array)
        for i in range(3):
            embossed[:, :, i] = convolve(img_array[:, :, i], kernel, mode='constant')
        # 偏移并归一化
        embossed = np.clip(embossed + 128, 0, 255).astype(np.uint8)
        return ImageProcessor.numpy_to_qimage(embossed)

    @staticmethod
    def apply_mosaic(image: QImage, block_size: int = 10) -> QImage:
        """马赛克效果"""
        img_array = ImageProcessor.qimage_to_numpy(image)
        h, w = img_array.shape[:2]
        for y in range(0, h, block_size):
            for x in range(0, w, block_size):
                block = img_array[y:y+block_size, x:x+block_size]
                if block.size > 0:
                    avg_color = np.mean(block, axis=(0,1)).astype(np.uint8)
                    img_array[y:y+block_size, x:x+block_size] = avg_color
        return ImageProcessor.numpy_to_qimage(img_array)

    @staticmethod
    def qimage_to_numpy(image: QImage) -> np.ndarray:
        """QImage 转 NumPy 数组"""
        image = image.convertToFormat(QImage.Format.Format_RGB32)
        width = image.width()
        height = image.height()
        ptr = image.constBits()
        ptr.setsize(height * width * 4)
        arr = np.frombuffer(ptr, np.uint8).reshape((height, width, 4))
        return arr[:, :, :3]  # 只取 RGB，忽略 Alpha

    @staticmethod
    def numpy_to_qimage(arr: np.ndarray) -> QImage:
        """NumPy 数组转 QImage"""
        h, w, c = arr.shape
        if c == 3:
            image = QImage(arr.data, w, h, w * 3, QImage.Format.Format_RGB888)
        else:
            image = QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888)
        return image.copy()
