import uiroc.device as device
import numpy as np  # do not delete, needed in eval()
import pandas as pd
from PyQt6.QtWidgets import QLineEdit, QCheckBox, QGroupBox, QWidget, QFileDialog, QLabel, QComboBox, QTableView
from PyQt6.QtCore import Qt
from pathlib import Path
from time import perf_counter

df_i2c = pd.DataFrame()


def write_register(add: int, subadd: int, data: str):
    d = f"!4!"
    d += f"{add}!{subadd}!{int(data, 2)}!255!"
    d += "$"
    device.write(d.encode())
    device.readline() # empties read buffer

def write_fifo(df: pd.DataFrame):
    for d in df.iloc():
        write_register(d["add"], d["subadd"], d["data"])

def read_register(add: int, subadd: int):
    d = f"!3!"
    d += f"{add}!{subadd}!"
    d += "$"
    device.write(d.encode())
    result = eval(device.readline())
    result = "{0:08b}".format(result)
    return result

def read_fifo(df: pd.DataFrame):
    output = list()
    for d in df.iloc():
        output.append(int(read_register(int(d["add"]), int(d["subadd"])), 2).to_bytes(length=1, byteorder='little')[0])
    return output

def set_value(weedget: QWidget, state=False, ui=None):
    # get properties from widget
    add = weedget.property("add")
    subadd = weedget.property("subadd")
    nbbits = weedget.property("nbbits")
    position = weedget.property("position")
    all_add = weedget.property("all_channels_add")
    all_subadd = weedget.property("all_channels_subadd")
    data = 0
    if isinstance(weedget, QLineEdit):
        data = int(weedget.text())
    if isinstance(weedget, QCheckBox) or isinstance(weedget, QGroupBox):
        data = int(state)
    if isinstance(weedget, QComboBox):
        data = int(weedget.i2cdata[weedget.currentIndex()], 2)

    # set a flag for data integrity
    dataOK = True
    if add is not None and subadd is not None and nbbits is not None and position is not None:
        pos = 8 - position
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
            dataOK = update_from_dataframe(df_temp)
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
            weedget.setStyleSheet("border: 2px solid rgb(200,0,0); color: rgb(200,0,0)")

    if ui is not None:
        update_tabwidget(ui)

def set_register_value(lineedit: QLineEdit, ui=None):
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

            if device.read_word(100) != "00000000":
                # write and read register and verify data integrity
                write_register(add, subadd, df_i2c.iloc[i, 2])
                data_read = read_register(add, subadd)
                if data_read != data:
                    dataOK = False
            else: res = data
    if ui is not None:
        update_regwidget(ui)

def save_file(window):
    home_dir = str(Path.home())
    filename = QFileDialog.getSaveFileName(window, 'Save file', home_dir, "CSV files (*.csv)")
    if filename[0]:
        df_i2c.to_csv(filename[0], sep=',', index=False)

def load_file(ui, window):
    home_dir = str(Path.home())
    filename = QFileDialog.getOpenFileName(window, 'Open file', home_dir, "CSV files (*.csv)")
    if filename[0]:
        df = pd.read_csv(filename[0], index_col=None, dtype={"add": int, "subadd": int, "data": str})
        update_from_dataframe(df, ui)

def update_from_dataframe(df: pd.DataFrame, ui=None):
    # update df_i2c with data from df
    # df can be partial and data can be partial too e.g. if data = xx1xxxxx only 1 bit will be updated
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
    if device.read_word(100) == "00000000": 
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

    if ui:
        update_allwidget(ui)
    
    print(f"i2c updated: {dataOK}")
    return dataOK

def update_tabwidget(ui):
    start_time = perf_counter()

    for lineedit in ui.tabWidget_i2c.findChildren(QLineEdit):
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
                dlsb = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == int(sub[0]))]
                dmsb = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == int(sub[1]))]
                data = str(dmsb["data"].values[0]) + str(dlsb["data"].values[0])
                lineedit.setText(str(int(data[(16 - position - nbbits):(16 - position)], 2)))
                lineedit.blockSignals(False)
        lineedit.setStyleSheet("")
        lineedit.setAlignment(Qt.AlignmentFlag.AlignLeft)
    
    stop1_time = perf_counter()

    for checkbox in ui.tabWidget_i2c.findChildren(QCheckBox):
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
    
    for groupbox in ui.tabWidget_i2c.findChildren(QGroupBox):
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

    for combobox in ui.tabWidget_i2c.findChildren(QComboBox):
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

    stop2_time = perf_counter()

    update_labels(ui)

    print(f"1: {stop1_time - start_time}\n2: {stop2_time - start_time}")

def update_regwidget(ui):    
    start_time = perf_counter()
    for lineedit in ui.page_i2cregister.findChildren(QLineEdit):
        add = lineedit.property("add")
        subadd = lineedit.property("subadd")
        if add is not None and subadd is not None:
            lineedit.blockSignals(True)
            d = df_i2c[(df_i2c["add"] == add) & (df_i2c["subadd"] == subadd)]
            data = d["data"].values[0]
            lineedit.setText(data)
            lineedit.blockSignals(False)
           
    ui.tableView_i2cdf.viewport().update()
    stop_time = perf_counter()
    print(f"3: {stop_time - start_time}")
    
def update_labels(ui):
    for label in ui.tabWidget_i2c.findChildren(QLabel):
        expression = label.property("expression")
        if expression is not None : label.setText(str(round(eval(expression), 3)) + " " + label.property("unit"))

def update_allwidget(ui):
    update_tabwidget(ui)
    update_regwidget(ui)

def verify_data(data_read, df: pd.DataFrame):
    # df will be modified by this function to be kept updated with values read
    dataOK = True
    for i, d in enumerate(df.iloc):
        if int(data_read[i]) != int(d["data"], 2):
            df.iloc[i, 2] = '{0:08b}'.format(int(data_read[i]))
            print(f"error i2c add{d['add']} subadd{d['subadd']}: read={'{0:08b}'.format(int(data_read[i]))} != sent={d['data']}")
            dataOK = False
    return dataOK

def multi_register_data(le: QLineEdit, add, subadd_lsb, subadd_msb, nbbits, position_lsb):
    position = 8 - position_lsb
    fmt = "{0:0" + str(nbbits) + "b}"
    data = fmt.format(int(le.text()))
    msbx = "".join(['x'] * (16 - nbbits - position_lsb))
    lsbx = "".join(['x'] * position_lsb)
    lsb = data[nbbits - position:] + lsbx
    msb = msbx + data[0:nbbits - position]
    df = pd.DataFrame([(add,subadd_lsb,lsb),(add,subadd_msb,msb)], columns=["add", "subadd", "data"])
    dataOK = update_from_dataframe(df)
    
    le.setStyleSheet("")
    le.setAlignment(Qt.AlignmentFlag.AlignLeft)
    
    if not dataOK:
        le.setStyleSheet("border: 2px solid rgb(200,0,0); color: rgb(200,0,0)")
    
    return dataOK, df
