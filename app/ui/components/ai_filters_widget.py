# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
    QCheckBox, QSpinBox, QComboBox, QGroupBox, QFormLayout, QFileDialog
)
from PyQt6.QtCore import Qt, pyqtSignal

from app.ui.components.icon_button import IconButton, icon_label
from app.core.i18n import _

class AIFiltersWidget(QWidget):
    state_changed = pyqtSignal()
    cuda_state_changed = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        ai_group = QGroupBox(_("AI Filters & Hardware Acceleration"))
        ai_layout = QFormLayout()
        
        self.chk_cuda = QCheckBox("⚡ CUDA")
        self.chk_cuda.setToolTip(_("Enable CUDA Hardware Acceleration"))
        
        self.chk_face_blur = QCheckBox(_("🙂 Face"))
        self.chk_face_blur.setToolTip(_("Face Blur"))
        self.spin_face_blur_pct = QSpinBox()
        self.spin_face_blur_pct.setRange(0, 100)
        self.spin_face_blur_pct.setValue(0)
        self.spin_face_blur_pct.setSuffix(_(" % top portion"))
        
        self.cb_face_blur_type = QComboBox()
        self.cb_face_blur_type.addItem(_("Square"), "Square")
        self.cb_face_blur_type.addItem(_("Circle/Ellipse"), "Ellipse")
        self.cb_face_blur_type.addItem(_("Replace with Image"), "Image")
        self.cb_face_blur_type.currentIndexChanged.connect(self.on_face_blur_type_changed)
        
        self.cb_face_blur_style = QComboBox()
        self.cb_face_blur_style.addItem(_("Gaussian (smooth)"), "Gaussian")
        self.cb_face_blur_style.addItem(_("Pixelate"), "Pixel")
        self.cb_face_blur_style.addItem(_("Box Blur"), "Box")
        self.cb_face_blur_style.addItem(_("Blackout (solid)"), "Blackout")
        
        self.spin_face_blur_strength = QSpinBox()
        self.spin_face_blur_strength.setRange(1, 100)
        self.spin_face_blur_strength.setValue(15)
        
        self.widget_face_image = QWidget()
        face_img_layout = QHBoxLayout(self.widget_face_image)
        face_img_layout.setContentsMargins(0, 0, 0, 0)
        self.txt_face_image_path = QLineEdit()
        self.txt_face_image_path.setPlaceholderText(_("Select replacement image..."))
        self.btn_face_image_browse = IconButton("📂", _("Browse..."))
        self.btn_face_image_browse.clicked.connect(self.browse_face_replacement_image)
        face_img_layout.addWidget(self.txt_face_image_path, 1)
        face_img_layout.addWidget(self.btn_face_image_browse)
        self.widget_face_image.setVisible(False)
        
        self.chk_bg_blur = QCheckBox(_("🌫️ BG"))
        self.chk_bg_blur.setToolTip(_("Background Blur"))
        self.spin_bg_strength = QSpinBox()
        self.spin_bg_strength.setRange(1, 499)
        self.spin_bg_strength.setSingleStep(2)
        self.spin_bg_strength.setValue(101)
        self.spin_bg_strength.setSuffix(_(" px kernel"))
        
        ai_layout.addRow(self.chk_cuda)
        self.spin_face_blur_pct.setToolTip(_("Face Blur: % top portion"))
        ai_layout.addRow(self.chk_face_blur, self.spin_face_blur_pct)
        ai_layout.addRow(icon_label("🔷", _("Shape/Replace Type"), self.cb_face_blur_type), self.cb_face_blur_type)
        ai_layout.addRow(icon_label("🎨", _("Blur Style"), self.cb_face_blur_style), self.cb_face_blur_style)
        ai_layout.addRow(icon_label("💪", _("Blur Strength / Pixel Size"), self.spin_face_blur_strength), self.spin_face_blur_strength)
        self.lbl_face_image = icon_label("🖼️", _("Replacement Image"), self.widget_face_image)
        self.lbl_face_image.setVisible(False)
        ai_layout.addRow(self.lbl_face_image, self.widget_face_image)
        self.spin_bg_strength.setToolTip(_("Background Blur Strength"))
        ai_layout.addRow(self.chk_bg_blur, self.spin_bg_strength)
        ai_group.setLayout(ai_layout)
        layout.addWidget(ai_group)
        
        self.chk_cuda.stateChanged.connect(lambda state: self.cuda_state_changed.emit(state == Qt.CheckState.Checked.value))
        self.chk_cuda.stateChanged.connect(self.state_changed.emit)
        self.chk_face_blur.stateChanged.connect(self.state_changed.emit)
        self.spin_face_blur_pct.valueChanged.connect(self.state_changed.emit)
        self.cb_face_blur_type.currentIndexChanged.connect(self.state_changed.emit)
        self.cb_face_blur_style.currentIndexChanged.connect(self.state_changed.emit)
        self.spin_face_blur_strength.valueChanged.connect(self.state_changed.emit)
        self.chk_bg_blur.stateChanged.connect(self.state_changed.emit)
        self.spin_bg_strength.valueChanged.connect(self.state_changed.emit)

    # Add on 08172026 @apacheservice68 | editor encapsulating all reset actions
    def reset_ui(self):
        self.txt_face_image_path.setText("")
        self.chk_cuda.setChecked(False)
        self.chk_face_blur.setChecked(False)
        self.chk_bg_blur.setChecked(False)
        self.spin_face_blur_pct.setValue(0)
        self.spin_face_blur_strength.setValue(15)
        self.spin_bg_strength.setValue(101)
        self.cb_face_blur_type.setCurrentIndex(0)
        self.cb_face_blur_style.setCurrentIndex(0)
        self.widget_face_image.setVisible(False)
        self.lbl_face_image.setVisible(False)

    def on_face_blur_type_changed(self):
        is_image = (self.cb_face_blur_type.currentData() == "Image")
        self.widget_face_image.setVisible(is_image)
        self.lbl_face_image.setVisible(is_image)

    def browse_face_replacement_image(self):
        file_path, _unused = QFileDialog.getOpenFileName(
            self, _("Select Replacement Image"), "", _("Image Files (*.png *.jpg *.jpeg);;All Files (*)")
        )
        if file_path:
            self.txt_face_image_path.setText(file_path)
            self.state_changed.emit()

    def get_state(self):
        return {
            'cuda': self.chk_cuda.isChecked(),
            'face_blur': self.chk_face_blur.isChecked(),
            'face_blur_pct': float(self.spin_face_blur_pct.value()),
            'face_blur_type': self.cb_face_blur_type.currentData(),
            'face_blur_image_path': self.txt_face_image_path.text(),
            'face_blur_style': self.cb_face_blur_style.currentData(),
            'face_blur_strength': self.spin_face_blur_strength.value(),
            'bg_blur': self.chk_bg_blur.isChecked(),
            'bg_blur_strength': self.spin_bg_strength.value()
        }

    @staticmethod
    def _select_data(combo, value):
        # 12062026 A missing or unknown value (older project file) falls back to the first entry
        combo.setCurrentIndex(max(0, combo.findData(value)))

    def set_state(self, state):
        self.chk_cuda.setChecked(state.get('cuda', False))
        self.chk_face_blur.setChecked(state.get('face_blur', False))
        self.spin_face_blur_pct.setValue(int(state.get('face_blur_pct', 0)))
        self._select_data(self.cb_face_blur_type, state.get('face_blur_type'))
        self.txt_face_image_path.setText(state.get('face_blur_image_path', ''))
        self._select_data(self.cb_face_blur_style, state.get('face_blur_style'))
        self.spin_face_blur_strength.setValue(state.get('face_blur_strength', 15))
        self.chk_bg_blur.setChecked(state.get('bg_blur', False))
        self.spin_bg_strength.setValue(state.get('bg_blur_strength', 101))
        self.on_face_blur_type_changed() # Update visibility
