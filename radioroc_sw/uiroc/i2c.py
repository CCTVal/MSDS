# Standard libraries
import pathlib
import time
import copy

# 3rd party packages
import numpy as np  # do not delete, needed in eval()
import pandas as pd
from qtpy import QtCore, QtWidgets

# Local sources
import uiroc.device as device

# Parameters
chipID = 1
addLength = 8
subaddLength = 8

# Global variables
df_i2c = pd.DataFrame()
tab_i2c = pd.DataFrame() # used for ASIC config. UI update
reg_i2c = pd.DataFrame() # used for register UI update

def get_bits(address: int, subaddress: int, bit_size: int, bit_offset_lsb: int) -> int:
    return int("{0:08b}".format(get(address, subaddress))[8 - bit_size - bit_offset_lsb:8 - bit_offset_lsb], 2)

def get(address : int, subaddress : int, safer=False) -> int :
    assert isinstance(address,    int)
    assert isinstance(subaddress, int)
    assert address    >=   0
    assert address    <  256
    assert subaddress >=   0
    assert subaddress <  256

    data = int(read_register(address, subaddress),2)

    if safer: # save to local & compare
        dataOK = verify_data([data], df_i2c)
        assert dataOK==True

    return data

def set_bit(address : int, subaddress : int, bit_offset_lsb: int, value : int, faster=False) -> None :
    set_bits(address, subaddress, 1, bit_offset_lsb, value, faster)
    return

def set_bits(address : int, subaddress : int, bit_size: int, bit_offset_lsb: int, value : int, faster=False) -> None :
    assert isinstance(address, int)
    assert isinstance(subaddress, int)
    assert isinstance(bit_offset_lsb, int)
    assert isinstance(bit_size, int)
    assert isinstance(value, int)
    assert address >= 0
    assert address < 256
    assert subaddress >= 0
    assert subaddress < 256
    assert bit_offset_lsb >= 0
    assert bit_offset_lsb < 8
    assert value >= 0
    assert value < 256
    assert bit_size >= 1
    assert bit_size < 9

    mask = (df_i2c["add"] == address) & (df_i2c["subadd"] == subaddress)
    data = "{0:08b}".format(df_i2c.iloc[mask, 2])
    new_data = "{0:08b}".format(value)
    data = data[0:8 - bit_offset_lsb - bit_size] + new_data[8 - bit_size:8] + data[7 - bit_offset_lsb + 1:8]

    if faster: # update local & write distant
        write_register(address, subaddress, data)
        df_i2c.iloc[mask,2] = data
    else: # safer : update local & write distant, read distant, compare with local
        update_from_dataframe(pd.DataFrame({'add': [address], 'subadd' : [subaddress], 'data': [data]}))
    return

def set_chipID(le: QtWidgets.QLineEdit):
    global chipID
    ID = le.text()
    if len(ID) < 4:
        print("invalid ID")
        le.setText("0001")
        chipID = 1
        return
    chipID = int(ID,2)
    print(f"chipID changed to {ID}")

def write_register_int(add: int, subadd: int, data: int) -> None:
    """
    Writes byte 'data' in the register located at address 'add' and subaddress 'subadd' in the ASIC.
    The byte is an integer.
    """
    assert isinstance(add, int)
    assert isinstance(subadd, int)
    assert add >= 0
    assert add < 256
    assert subadd >= 0
    assert subadd < 256
    assert data >= 0
    assert data < 256

    write_register(add, subadd, str(data))
    return

def write_register(add: int, subadd: int, data: str):
    """
    Writes byte 'data' in the register located at address 'add' and subaddress 'subadd' in the ASIC.
    The byte is a string comprised of 0 and 1 of type str e.g. "01010010" represents the hexadecimal number 0x52.
    """
    #initialize w60
    device.write_word(60, "00000000")
    #enable I2C clock
    add0 = device.read_word(0)
    device.write_word(0, add0[0] + "1" + add0[2:8])

    add_format = "{{0:#0{}b}}".format(addLength+2)
    subadd_format = "{{0:#0{}b}}".format(subaddLength+2)
    fulladd = add_format.format(add)[2:] + subadd_format.format(subadd)[2:]
    fulladd = int(fulladd, 2).to_bytes(2, byteorder='big')

    i2c_data = chipID.to_bytes(1, byteorder='big') +\
               fulladd +\
               int(data, 2).to_bytes(1, byteorder='little')
    
    device.write_words(56, i2c_data, len(i2c_data))
    device.write_word(60, "00000010")

    test = 0
    #wait for w4 flag
    while device.read_word(4)[7] != '1' and test < 1000:
        test += 1

    if test == 1000:
        print("i2c.write_register timeout !")
        return

    #data software OK
    device.write_word(60, "00000100")
    #disable i2c clock
    device.write_word(0, add0[0] + "0" + add0[2:8])

    #print(f"write add: {'{0:011b}'.format(add)} - subadd: {'{0:05b}'.format(subadd)} - data: {data}")

def write_fifo(df: pd.DataFrame):
    """
    Writes the data in the pandas dataframe with columns [add, subadd, data]. One data per row.
    """
    #initialize w60
    device.write_word(60, "00000000")
    #enable I2C clock
    add0 = device.read_word(0)
    device.write_word(0, add0[0] + "1" + add0[2:8])

    nb_data = len(df.index) * 4
    i2c_data = b''

    i = 0
    add_format = "{{0:#0{}b}}".format(addLength+2)
    subadd_format = "{{0:#0{}b}}".format(subaddLength+2)
    for d in df.iloc:
        fulladd = add_format.format(int(d["add"]))[2:] + subadd_format.format(int(d["subadd"]))[2:]
        i2c_data += chipID.to_bytes(1, byteorder='little')
        i2c_data += int(fulladd, 2).to_bytes(2, byteorder='big')
        i2c_data += int(str(d["data"]), 2).to_bytes(1, byteorder='little')

    nb_cycles = int(nb_data / 256)
    remaining = int(nb_data % 256)

    if nb_cycles > 0:
        for i in range(nb_cycles):
            i2c_temp = i2c_data[i*256:i*256+256]

            device.write_words(56, i2c_temp, len(i2c_temp))
            device.write_word(60, "00000000")
            device.write_word(60, "00000010")

            test = 0
            while device.read_word(4)[7] != '1' and test < 1000:
                test += 1

            if test == 1000:
                print("i2c.write_fifo timeout!")

            device.write_word(60, "00000100")
    if remaining > 0:
        i2c_temp = i2c_data[nb_cycles*256:nb_cycles*256+remaining]

        device.write_words(56, i2c_temp, len(i2c_temp))
        device.write_word(60, "00000000")
        device.write_word(60, "00000010")

        test = 0
        while device.read_word(4)[7] != '1' and test < 1000:
            test += 1

        if test == 1000:
            print("i2c.write_fifo timeout!")

        device.write_word(60, "00000100")

    #disable i2c clock
    device.write_word(0, add0[0] + "0" + add0[2:8])
    
def read_register(add: int, subadd: int) -> str:
    """
    Reads byte in the register located at address 'add' and subaddress 'subadd' in the ASIC.
    The returned byte is a string comprised of 0 and 1 of type str e.g. "01010010" represents the hexadecimal number 0x52.
    """
    # initialize w60
    device.write_word(60, "00000000")
    # enable I2C clock
    add0 = device.read_word(0)
    device.write_word(0, add0[0] + "1" + add0[2:8])

    add_format = "{{0:#0{}b}}".format(addLength+2)
    subadd_format = "{{0:#0{}b}}".format(subaddLength+2)
    fulladd = add_format.format(add)[2:] + subadd_format.format(subadd)[2:]
    fulladd = int(fulladd, 2).to_bytes(2, byteorder='big')

    i2c_data = (128 + chipID).to_bytes(1, byteorder='big') +\
               fulladd +\
               b'\x00'

    device.write_words(56, i2c_data, len(i2c_data))
    device.write_word(60, "00000010")

    test = 0
    #wait for w4 flag
    while device.read_word(4)[7] != '1' and test < 1000:
        test += 1

    if test == 1000:
        print("i2c.read_register timeout !")
        return ""

    result = device.read_word(55)

    #data software OK
    device.write_word(60, "00000100")
    #disable i2c clock
    device.write_word(0, add0[0] + "0" + add0[2:8])

    #print(f"read add: {'{0:011b}'.format(add)} - subadd: {'{0:05b}'.format(subadd)} - data: {result}")

    return result

def read_fifo(df: pd.DataFrame) -> bytes:
    """
    Reads the data in the pandas dataframe with columns [add, subadd(, data)]. One data per row. The values in the column data are irrelevant.
    Returns a bytes() array.
    """
    #initialize w60
    device.write_word(60, "00000000")
    #enable I2C clock
    add0 = device.read_word(0)
    device.write_word(0, add0[0] + "1" + add0[2:8])

    nb_data = len(df.index) * 4
    i2c_data = b''

    i = 0
    add_format = "{{0:#0{}b}}".format(addLength+2)
    subadd_format = "{{0:#0{}b}}".format(subaddLength+2)
    for d in df.iloc:
        fulladd = add_format.format(int(d["add"]))[2:] + subadd_format.format(int(d["subadd"]))[2:]
        i2c_data += (128 + chipID).to_bytes(1, byteorder='little')
        i2c_data += int(fulladd, 2).to_bytes(2, byteorder='big')
        i2c_data += (0).to_bytes(1, byteorder='little')

    nb_cycles = int(nb_data / 256)
    remaining = int(nb_data % 256)

    if nb_cycles > 0:
        for i in range(nb_cycles):
            i2c_temp = i2c_data[i*256:i*256+256]

            device.write_words(56, i2c_temp, len(i2c_temp))
            device.write_word(60, "00000000")
            device.write_word(60, "00000010")

            test = 0
            while device.read_word(4)[7] != '1' and test < 1000:
                test += 1

            if test == 1000:
                print("i2c.read_fifo timeout!")

            device.write_word(60, "00000100")
    if remaining > 0:
        i2c_temp = i2c_data[nb_cycles*256:nb_cycles*256+remaining]

        device.write_words(56, i2c_temp, len(i2c_temp))
        device.write_word(60, "00000000")
        device.write_word(60, "00000010")

        test = 0
        while device.read_word(4)[7] != '1' and test < 1000:
            test += 1

        if test == 1000:
            print("i2c.read_fifo timeout!")

        device.write_word(60, "00000100")

    #data to read
    output = device.read_words(55, int(nb_data/4))

    #disable i2c clock
    device.write_word(0, add0[0] + "0" + add0[2:8])
    return output
    
def read_all(ui):
    """
    Reads the registers data in the whole ASIC and updates the UI.
    """
    global df_i2c
    if device.dev is None: return
    data_read = read_fifo(df_i2c)
    for i, d in enumerate(data_read):
        df_i2c.iloc[i, 2] = '{0:08b}'.format(int(d))
    update_allwidget(ui)

def set_value(weedget: QtWidgets.QWidget, state=False, ui=None, no_write=False):
    """
    Works with the UI widgets. Widgets connected to this function must contain the following properties:
        - add: target register address
        - subadd: target register subaddress
        - nbbits: number of bits of data
        - position: LSB position of the data in the register byte.
        - all_channels_add: boolean set to True to write the same data in address add to add+63
        - all_channels_subadd: boolean set to True to write the same data in subaddress subadd to subadd+63
    """
    # get properties from widget
    add = weedget.property("add")
    subadd = weedget.property("subadd")
    nbbits = weedget.property("nbbits")
    position = weedget.property("position")
    all_add = weedget.property("all_channels_add")
    all_subadd = weedget.property("all_channels_subadd")
    data = 0

    # set a flag for data integrity
    dataOK = True
    if add is not None and subadd is not None and nbbits is not None and position is not None:
        pos = 8 - position
        if isinstance(weedget, QtWidgets.QLineEdit):
            # get current data
            current_data = 0
            if (nbbits + position) <= 8:
                current_data = int((df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == subadd)]).iloc[0,2][pos - nbbits:pos], 2)
            else:
                sub = str(subadd).split(',')
                current_data = (df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == int(sub[1]))]).iloc[0,2] + (df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == int(sub[0]))]).iloc[0,2]
                current_data = int(current_data[16 - position - nbbits:16 - position],2)
            if weedget.text() != "":
                data = int(weedget.text())
                if data == current_data and not all_add:
                    weedget.setStyleSheet(weedget.default_style)
                    weedget.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
                    return
            # if data is empty, write back current data
            else:
                data = current_data
                weedget.setText(str(data))
                weedget.setStyleSheet(weedget.default_style)
                weedget.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
                return
        if isinstance(weedget, QtWidgets.QCheckBox) or isinstance(weedget, QtWidgets.QGroupBox):
            data = int(state)
        if isinstance(weedget, QtWidgets.QComboBox):
            data = int(weedget.i2cdata[weedget.currentIndex()], 2)
        if isinstance(weedget, QtWidgets.QPushButton):
            data = 1 - int(weedget.isChecked())
        if all_add or all_subadd:
            if all_add:
                df_temp = df_i2c[(df_i2c["add"] >= add) & (df_i2c["add"] < add + 64) & (df_i2c["subadd"] == subadd)]
            else:
                df_temp = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] < subadd + 64) & (df_i2c["subadd"] >= subadd)]

            # get current value and insert new value at pos
            for ch in range(64):
                old_data = list(df_temp.iloc[ch, 2])
                df_temp.iat[ch, 2] = "".join(old_data[0:pos - nbbits] + list(("{0:0"+str(nbbits)+"b}").format(data)) + old_data[pos:])
            # write and read register and verify data integrity
            dataOK = update_from_dataframe(df_temp, no_write=no_write)
            res = df_temp.iloc[0, 2][pos - nbbits:pos]
        else:
            if (nbbits + position) > 8:
                sub = str(subadd).split(',')
                dataOK, df = multi_register_data(weedget, add, int(sub[0]), int(sub[1]), nbbits, position)
                res = str(df.iloc[1]["data"]) + str(df.iloc[0]["data"])
                res = res[(16 - position - nbbits):(16 - position)]
            else:
                # read current value and insert new value at pos
                i = df_i2c.index[(df_i2c["add"] == add) & (df_i2c["subadd"] == subadd)].tolist()[0]
                old_data = list(df_i2c.iloc[i, 2])
                data_list = old_data[0:pos - nbbits] + list(("{0:0"+str(nbbits)+"b}").format(data)) + old_data[pos:]
                new_data = "".join(data_list)
                df_i2c.iloc[i, 2] = new_data

                if device.dev is not None and not no_write:
                    if device.read_word(100) != "00000000":
                        # write and read register and verify data integrity
                        write_register(add, subadd, df_i2c.iloc[i, 2])
                        data_read = read_register(add, subadd)
                        res = data_read[pos - nbbits:pos]
                        if data_read != new_data:
                            dataOK = False
                else: res = new_data[pos - nbbits:pos]

        # if dataOK is false, style the QLineEdit to signal an error
        if not dataOK:
            print("i2c error")
            if isinstance(weedget, QtWidgets.QLineEdit):
                weedget.setStyleSheet(weedget.error_style)

    if ui is not None:
        update_tabwidget(ui)

def set_register_value(lineedit: QtWidgets.QLineEdit, ui=None, no_write=False):
    """
    Works with the UI widget WLineEdit_register. Widgets connected to this function must contain the following properties:
        - add: target register address
        - subadd: target register subaddress
        - all_channels_add: boolean set to True to write the same data in address add to add+63
        - all_channels_subadd: boolean set to True to write the same data in subaddress subadd to subadd+63
    """
    # get properties from widget
    add = lineedit.property("add")
    subadd = lineedit.property("subadd")
    all_add = lineedit.property("all_channels_add")
    all_subadd = lineedit.property("all_channels_subadd")
    data = 0

    data = lineedit.text()

    # set a flag for data integrity
    dataOK = True
    if add is not None and subadd is not None:
        if all_add or all_subadd:
            if all_add:
                df_temp = df_i2c[(df_i2c["add"] >= add) & (df_i2c["add"] < add + 64) & (df_i2c["subadd"] == subadd)]
            else:
                df_temp = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] < subadd + 64) & (df_i2c["subadd"] >= subadd)]

            for ch in range(64):
                df_temp.iloc[ch, 2] = data
            # write and read register and verify data integrity
            dataOK = update_from_dataframe(df_temp)
            res = df_temp.iloc[0, 2]
        else:
            i = df_i2c.index[(df_i2c["add"] == add) & (df_i2c["subadd"] == subadd)].tolist()[0]
            df_i2c.iloc[i, 2] = data

            if device.read_word(100) != "00000000" and not no_write:
                # write and read register and verify data integrity
                write_register(add, subadd, df_i2c.iloc[i, 2])
                data_read = read_register(add, subadd)
                if data_read != data:
                    dataOK = False
                    print("i2c error")
            else: res = data
    if ui is not None:
        update_regwidget(ui)

def save_file(window):
    home_dir = str(pathlib.Path.home())
    filename = QtWidgets.QFileDialog.getSaveFileName(window, 'Save file', home_dir, "CSV files (*.csv)")
    if filename[0]:
        df_i2c.to_csv(filename[0], sep=',', index=False)

def load_file(ui, window):
    home_dir = str(pathlib.Path.home())
    filename = QtWidgets.QFileDialog.getOpenFileName(window, 'Open file', home_dir, "CSV files (*.csv)")
    if filename[0]:
        df = pd.read_csv(filename[0], index_col=None, dtype={"add": int, "subadd": int, "data": str})
        update_from_dataframe(df, ui)

def update_from_dataframe(df: pd.DataFrame, ui=None, no_write=False):
    """
    Updates df_i2c with data from df.
    df can be partial and data can be partial too e.g. if data = xx1xxxxx only 1 bit will be updated.
    If ui is None the UI won't be updated with register values. May be useful for automated tests such as s-curves where
    the threshold value is updated during test but register are reset to their base state at the end.
    """
    dataOK = True
    for i, l in enumerate(df.iloc()):
        index = df_i2c.index[(df_i2c["add"] == l["add"]) & (df_i2c["subadd"] == l["subadd"])].tolist()[0]
        data = list(df_i2c.iloc[index, 2])
        for j, b in enumerate(list(l["data"])):
            if b == '0' or b == '1':
                data[j] = b

        data = "".join(data)
        df.iloc[i, 2] = data
        df_i2c.iloc[index, 2] = data

    # check board connection
    if device.read_word(100) == "00000000" or no_write:
        if ui:
            update_allwidget(ui)
        return dataOK
    
    write_fifo(df)
    data_read = read_fifo(df)
    dataOK = verify_data(data_read, df)
    # if data not OK update the full dataframe
    if not dataOK:
        data_read = read_fifo(df_i2c)
        dataOK = verify_data(data_read, df_i2c)
        print("i2c error")

    if ui:
        update_allwidget(ui)
        print(f"ASIC config. UI updated")

    return dataOK

def update_tabwidget(ui):
    """
    Updates ASIC config. widgets with data from df_i2c.
    """
    global tab_i2c
    # creates tab_i2c at soft start-up
    if tab_i2c.empty:
        tab_i2c = copy.copy(df_i2c)
        tab_i2c["data"] = "0"
    # don't update if no difference between df_i2c and the last update.
    diftab_i2c = tab_i2c.compare(df_i2c, keep_shape=True)
    diftab_i2c = diftab_i2c['data'].dropna()
    if diftab_i2c.empty: return

    start_time = time.perf_counter()

    for lineedit in ui.tabWidget_i2c.findChildren(QtWidgets.QLineEdit):
        add = lineedit.property("add")
        subadd = lineedit.property("subadd")
        nbbits = lineedit.property("nbbits")
        position =lineedit.property("position")
        if add is not None and subadd is not None and nbbits is not None and position is not None :
            if position + nbbits <= 8:
                pos = 8 - position
                lineedit.blockSignals(True)
                d = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == subadd)]
                data = d["data"].values[0]
                data = "".join(list(data)[pos - nbbits:pos])
                lineedit.setText(str(int(data, 2)))
                lineedit.blockSignals(False)
            else:
                sub = str(subadd).split(',')
                lineedit.blockSignals(True)
                d = df_i2c[(df_i2c["add"] == add) & ((df_i2c["subadd"] == int(sub[0])) | (df_i2c["subadd"] == int(sub[1])))]
                subadd_order = (int)(sub[0] < sub[1])
                data = str(d["data"].values[subadd_order]) + str(d["data"].values[1-subadd_order])
                lineedit.setText(str(int(data[(16 - position - nbbits):(16 - position)], 2)))
                lineedit.blockSignals(False)
    
    for checkbox in ui.tabWidget_i2c.findChildren(QtWidgets.QCheckBox):
        add = checkbox.property("add")
        subadd = checkbox.property("subadd")
        position = checkbox.property("position")
        if add is not None and subadd is not None and position is not None :
            pos = 8 - position
            checkbox.blockSignals(True)
            d = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == subadd)]
            data = d["data"].values[0]
            data = bool(data[pos - 1:pos] == '1')
            checkbox.setChecked(data)
            checkbox.blockSignals(False)
    
    for groupbox in ui.tabWidget_i2c.findChildren(QtWidgets.QGroupBox):
        add = groupbox.property("add")
        subadd = groupbox.property("subadd")
        position = groupbox.property("position")
        if add is not None and subadd is not None and position is not None :
            pos = 8 - position
            groupbox.blockSignals(True)
            d = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == subadd)]
            data = d["data"].values[0]
            data = bool(data[pos - 1:pos] == '1')
            groupbox.setChecked(data)
            groupbox.blockSignals(False)

    for combobox in ui.tabWidget_i2c.findChildren(QtWidgets.QComboBox):
        add = combobox.property("add")
        subadd = combobox.property("subadd")
        nbbits = combobox.property("nbbits")
        position = combobox.property("position")
        if add is not None and subadd is not None and nbbits is not None and position is not None :
            pos = 8 - position
            combobox.blockSignals(True)
            d = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == subadd)]
            data = d["data"].values[0]
            data = "".join(list(data)[pos - nbbits:pos])
            index = 0
            for i in range(len(combobox.i2cdata)):
                if combobox.i2cdata[i] == data:
                    index = i
                    break
            combobox.setCurrentIndex(index)
            combobox.blockSignals(False)
    
    update_labels(ui)

    tab_i2c = copy.copy(df_i2c)
    stop_time = time.perf_counter()
    # print(f"standard: {stop_time - start_time}")

def update_regwidget(ui):
    """
    Updates ASIC config. widgets in register mode with data from df_i2c.
    """
    global reg_i2c
    # creates tab_i2c at soft start-up
    if reg_i2c.empty:
        reg_i2c = copy.copy(df_i2c)
        reg_i2c["data"] = "0"
    # don't update if no difference between df_i2c and the last update.
    difreg_i2c = reg_i2c.compare(df_i2c, keep_shape=True)
    difreg_i2c = difreg_i2c['data'].dropna()
    if difreg_i2c.empty: return
    
    start_time = time.perf_counter()
    for lineedit in ui.page_i2cregister.findChildren(QtWidgets.QLineEdit):
        add = lineedit.property("add")
        subadd = lineedit.property("subadd")
        if add is not None and subadd is not None:
            lineedit.blockSignals(True)
            d = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == subadd)]
            data = d["data"].values[0]
            lineedit.setText(data)
            lineedit.blockSignals(False)

    br = ui.page_i2cregister.findChild(QtWidgets.QTextBrowser, "textBrowser_dfi2c")
    if br is not None:
        textBrowser_set_i2c(ui)
    stop_time = time.perf_counter()
    
    reg_i2c = copy.copy(df_i2c)
    # print(f"registers: {stop_time - start_time}")
    
def update_labels(ui):
    """
    Updates ASIC config. labels.
    """ 
    for label in ui.tabWidget_i2c.findChildren(QtWidgets.QLabel):
        expression = label.property("expression")
        np.seterr(all='raise')
        if expression is not None : 
            try:
                label.setText(str(round(eval(expression), 3)) + " " + label.property("unit"))
            except (ZeroDivisionError, FloatingPointError):
                label.setText("N/A")

def update_allwidget(ui):
    """
    Updates all widgets and labels with data from df_i2c.
    """
    update_tabwidget(ui)
    update_regwidget(ui)

def verify_data(data_read, df: pd.DataFrame):
    """
    Compare data from data_read and dataframe df.
    Input dataframe will be modified by this function to be kept updated with values read.
    Returns False if there are discrepancies.
    """
    dataOK = True
    for i, d in enumerate(df.iloc):
        if int(data_read[i]) != int(d["data"], 2):
            df.iloc[i, 2] = '{0:08b}'.format(int(data_read[i]))
            print(f"error i2c add{d['add']} subadd{d['subadd']}: read={'{0:08b}'.format(int(data_read[i]))} != sent={d['data']}")
            dataOK = False
    return dataOK

def multi_register_data(le: QtWidgets.QLineEdit, add, subadd_lsb, subadd_msb, nbbits, position_lsb):
    """
    Used in set_value() when properties nbbits + position > 8 meaning the data is spread on more than one register (e.g. threshold DACs are 10 bits).
    In this case the property subadd must contain the two subadds containing the data with the format 2,3 where subadd 2 contains the LSB bits and subadd 3
    contains the MSB bits.
    """
    position = 8 - position_lsb
    fmt = "{0:0" + str(nbbits) + "b}"
    data = fmt.format(int(le.text()))
    msbx = "".join(['x'] * (16 - nbbits - position_lsb))
    lsbx = "".join(['x'] * position_lsb)
    lsb = data[nbbits - position:] + lsbx
    msb = msbx + data[0:nbbits - position]
    df = pd.DataFrame([(add,subadd_lsb,lsb),(add,subadd_msb,msb)], columns=["add", "subadd", "data"])
    dataOK = update_from_dataframe(df)
    
    le.setStyleSheet(le.default_style)
    le.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
    
    if not dataOK:
        le.setStyleSheet(le.error_style)
    
    return dataOK, df

def textBrowser_set_i2c(ui):
    str_i2c = ""
    for add in df_i2c["add"].unique():
        str_i2c += f"add {format(add, '02')}: "
        for data in (df_i2c[(df_i2c["add"] == add)])["data"]:
            str_i2c += f"{format(int(data,2), '02x')} "
        str_i2c += "\n"
    
    ui.textBrowser_dfi2c.setText(str_i2c)
