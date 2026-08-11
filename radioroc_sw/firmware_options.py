import uiroc.device as device
from qtpy.QtWidgets import QComboBox, QLineEdit


def init(ui):
    ui.comboBox_selDev.setGeometry(0, 0, 0, 0)
    ui.lineEdit_trigio0.setVisible(False)
    ui.lineEdit_trigio1.setVisible(False)
    ui.lineEdit_trigio4.setVisible(False)
    ui.lineEdit_trigio5.setVisible(False)
    ui.lineEdit_trigio0.returnPressed.connect(lambda: device.write_word(105, format(int(ui.lineEdit_trigio0.text()), '#08b')))
    ui.lineEdit_trigio0.focus_out.connect(lambda: device.write_word(105, format(int(ui.lineEdit_trigio0.text()), '#08b')))
    ui.lineEdit_trigio1.returnPressed.connect(lambda: device.write_word(106, format(int(ui.lineEdit_trigio1.text()), '#08b')))
    ui.lineEdit_trigio1.focus_out.connect(lambda: device.write_word(106, format(int(ui.lineEdit_trigio1.text()), '#08b')))
    ui.lineEdit_trigio2.returnPressed.connect(lambda: device.write_word(107, format(int(ui.lineEdit_trigio2.text()), '#08b')))
    ui.lineEdit_trigio2.focus_out.connect(lambda: device.write_word(107, format(int(ui.lineEdit_trigio2.text()), '#08b')))
    ui.lineEdit_trigio4.returnPressed.connect(lambda: device.write_word(108, format(int(ui.lineEdit_trigio4.text()), '#08b')))
    ui.lineEdit_trigio4.focus_out.connect(lambda: device.write_word(108, format(int(ui.lineEdit_trigio4.text()), '#08b')))
    ui.lineEdit_trigio5.returnPressed.connect(lambda: device.write_word(109, format(int(ui.lineEdit_trigio5.text()), '#08b')))
    ui.lineEdit_trigio5.focus_out.connect(lambda: device.write_word(109, format(int(ui.lineEdit_trigio5.text()), '#08b')))
    ui.checkBox_valevt.clicked.connect(lambda state: valevt(state))
    ui.comboBox_IO0.currentIndexChanged.connect(lambda:set_io(ui))
    ui.comboBox_IO1.currentIndexChanged.connect(lambda:set_io(ui))
    ui.comboBox_IO2.currentIndexChanged.connect(lambda:set_io(ui))
    ui.comboBox_IO4.currentIndexChanged.connect(lambda:set_io(ui))
    ui.comboBox_IO5.currentIndexChanged.connect(lambda:set_io(ui))


def set_io(ui):
    list_cb = [ui.comboBox_IO5,ui.comboBox_IO4,ui.comboBox_IO2,ui.comboBox_IO1,ui.comboBox_IO0]
    list_le = [ui.lineEdit_trigio5,ui.lineEdit_trigio4,ui.lineEdit_trigio2,ui.lineEdit_trigio1,ui.lineEdit_trigio0]
    list_ = zip(list_cb,list_le)
    wd = ""
    for cb, le in list_:
        wd += format(cb.currentIndex(), '03b')
        if cb.currentIndex() == 0:
            le.setVisible(True)
        else: le.setVisible(False)
    device.write_word(77, wd[7:])
    device.write_word(78, wd[:7])

def valevt(state):
    w0 = device.read_word(0)
    device.write_word(0, w0[:7] + str(int(state)))
