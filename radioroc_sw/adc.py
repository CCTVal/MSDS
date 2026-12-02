# Standard libraries
import datetime
import os
import string
from tempfile import gettempdir
import threading
from time import sleep, perf_counter
import mmap

# 3rd party packages
import numpy as np
from matplotlib.figure import Figure

# Local sources
import uiroc.device as device
import uiroc.i2c as i2c
import uiroc.weedgets as weedgets

# UI initialization
hg, lg = [], []
path = ""
canvas_adcAcqHG = weedgets.WFigureCanvas(Figure(), True)
canvas_adcAcqLG = weedgets.WFigureCanvas(Figure(), True)
canvas_adcChannelHG = weedgets.WFigureCanvas(Figure(), True)
canvas_adcChannelLG = weedgets.WFigureCanvas(Figure(), True)
thread_adc = threading.Thread()
event_cancel_adc = threading.Event()
progress = 0
nb_acq = 0

def init(ui, window):
    # get temp directory path for default data save path
    temp_path = gettempdir()
    temp_path = temp_path.replace("\\","/")  # windows OS only

    ui.init_canvas(canvas_adcAcqHG, ui.widget_adcAcqHG)
    ui.init_canvas(canvas_adcAcqLG, ui.widget_adcAcqLG)
    ui.init_canvas(canvas_adcChannelHG, ui.widget_adcChannelHG)
    ui.init_canvas(canvas_adcChannelLG, ui.widget_adcChannelLG)
    
    ui.checkBox_trig_ext_source.setVisible(False)
    ui.checkBox_hold_ext_source.setVisible(False)
    ui.label_tmux_8.setVisible(False)
    ui.label_tmux_11.setVisible(False)
    # canvas_adcChannelHG.paint_event.connect(lambda : update_fit_minmax(ui.lineEdit_xmin_fitHG, ui.lineEdit_xmax_fitHG))
    ui.pushButton_adcStart.clicked.connect(lambda: start_adc(ui))
    ui.pushButton_adcPath.clicked.connect(lambda: ui.set_savepathdir(ui.lineEdit_acqPath))
    ui.pushButton_adcLoad.clicked.connect(lambda: load_adc_data(ui, window))
    ui.comboBox_adcTriggerType.activated.connect(lambda: cbx_type_handle(ui))
    ui.checkBox_adcExtHold.stateChanged.connect(lambda: set_visible([ui.lineEdit_adcHoldDelay,ui.label_adcHoldDelay,ui.checkBox_hold_ext_source],ui.checkBox_adcExtHold.isChecked()))
    ui.checkBox_hold_ext_source.clicked.connect(lambda state : hold_ext_source(state))
    ui.checkBox_hold_ext_source.stateChanged.connect(lambda : set_invisible([ui.lineEdit_adcHoldDelay,ui.label_adcHoldDelay] ,ui.checkBox_hold_ext_source.isChecked()))
    ui.checkBox_hold_ext_source.stateChanged.connect(lambda : set_visible(ui.label_tmux_11 ,ui.checkBox_hold_ext_source.isChecked()))
    ui.checkBox_adcSynchroTrigger.stateChanged.connect(lambda : set_visible(ui.checkBox_trig_ext_source, ui.checkBox_adcSynchroTrigger.isChecked()))
    ui.checkBox_trig_ext_source.stateChanged.connect(lambda : set_visible(ui.label_tmux_8, ui.checkBox_trig_ext_source.isChecked()))
    ui.checkBox_trig_ext_source.clicked.connect(lambda state : trig_ext_source(state))
    ui.comboBox_adcT1.activated.connect(lambda: set_visible([ui.lineEdit_T1,ui.label_adcT1Ind],ui.comboBox_adcT1.currentIndex()==3))
    ui.comboBox_adcT2.activated.connect(lambda: set_visible([ui.lineEdit_T2,ui.label_adcT2Ind],ui.comboBox_adcT2.currentIndex()==3))
    ui.lineEdit_acqPath.setText(temp_path)
    ui.label_adcCurrentAcq.setText("")
    ui.spinBox_adcchannel.valueChanged.connect(lambda ch: plot(canvas_adcChannelHG,canvas_adcChannelLG,ch,0))
    ui.spinBox_adcacq.valueChanged.connect(lambda acq: plot(canvas_adcAcqHG,canvas_adcAcqLG,acq,1))
    # ui.pushButton_fitmenuHG.clicked.connect(lambda: ui.slide_groupbox(ui.pushButton_fitmenuHG, ui.groupBox_fitHG, False, 131))
    # ui.pushButton_fitHG.clicked.connect(lambda: fitHG(ui.spinBox_adcchannel,ui.lineEdit_xmin_fitHG, ui.lineEdit_xmax_fitHG))
    ui.progressBar_adcacq.set_progress(0)
    l = [ui.label_adcT2, ui.comboBox_adcT2, ui.lineEdit_T1, ui.lineEdit_T2, ui.label_adcWdw, ui.lineEdit_adcWdw]
    l += [ui.label_adcNbTrig, ui.lineEdit_adcNbTrig, ui.label_adcHoldDelay, ui.lineEdit_adcHoldDelay, ui.label_adcT1Ind, ui.label_adcT2Ind]
    set_visible(l, False)

def start_adc(ui):
    global thread_adc, path, progress, nb_acq

    # Cancel acquisition if it is running
    if thread_adc.is_alive():
        ui.pushButton_adcStart.setText("Cancelling...")
        ui.pushButton_adcStart.repaint()
        ui.pushButton_adcStart.setEnabled(False)
        event_cancel_adc.set()
        thread_adc.join()
        ui.progressBar_adcacq.set_progress(0)
        ui.pushButton_adcStart.setEnabled(True)
        return
    
    # check if another thread is running
    if ui.thread_alive():
        print("Another measurement is currently running, acquisition aborted.")
        return

    ui.pushButton_adcStart.setText("Stop acquisition")

    # Set hold_ext and trig_ext parameters
    i2c65_12 = i2c.read_register(65, 12)
    hold = "1" if ui.checkBox_adcExtHold.isChecked() else "0"
    trig = "0000" if ui.checkBox_adcExtTrig.isChecked() else i2c65_12[4:]
    i2c.write_register(65, 12, i2c65_12[:3] + hold + trig)

    # Set number of acquisition
    nb_acq = int(ui.lineEdit_acqNb.text()) if ui.lineEdit_acqNb.text().isdigit() else 1
    
    cbx_type = ui.comboBox_adcTriggerType.currentIndex()
    ext_hold = format(int(ui.lineEdit_adcHoldDelay.text())//5, '012b')

    # individual t1 channel
    w22 = f"00{format(int(ui.lineEdit_T1.text()), '06b')}" if ui.comboBox_adcT1.currentIndex() == 3 else "00000000"
    # individual t2 channel
    w23 = f"00{format(int(ui.lineEdit_T2.text()), '06b')}" if ui.comboBox_adcT2.currentIndex() == 3 else "00000000"
    # time window for coincidence
    w24 = format(int(ui.lineEdit_adcWdw.text())//5, '08b')
    # sel t1 + rstn + holdext + trigext + trig_type
    w25 = f"{format(ui.comboBox_adcT1.currentIndex(), '03b')}{int(ui.checkBox_adcRstn.isChecked())}{int(ui.checkBox_adcExtHold.isChecked())}{int(ui.checkBox_adcExtTrig.isChecked())}{format(cbx_type, '02b')}"
    # external hold delay LSB
    w26 = ext_hold[4:] if ui.checkBox_adcExtHold.isChecked() else "00000000"
    # nb of required trigger in time window to start DAQ
    w27 = f"00{format(int(ui.lineEdit_adcNbTrig.text()), '06b')}"
    # external hold delay MSB + sel t2
    w30 = f"{ext_hold[:4]}{format(ui.comboBox_adcT2.currentIndex(), '03b')}" if ui.checkBox_adcExtHold.isChecked() else f"00000{format(ui.comboBox_adcT2.currentIndex(), '03b')}"
    # conversion delay
    w31 = format(int(ui.lineEdit_adcConvDelay.text())//40, '08b')

    device.write_word(22, w22)
    device.write_word(23, w23)
    device.write_word(24, w24)
    device.write_word(25, w25)
    device.write_word(26, w26)
    device.write_word(27, w27)
    device.write_word(30, w30)
    device.write_word(31, w31)

    progress = 0
    path = ui.lineEdit_acqPath.text()
    if not os.path.isdir(path) :
        path = gettempdir()
        path = path.replace("\\","/")  # windows OS only
    path += "/ADC_" + datetime.datetime.now().strftime("%Y-%m-%d-%Hh%Mm%S")
    os.mkdir(path)

    # Save SC config in file
    i2c.df_i2c.to_csv(path + "/sc.txt", sep=',', index=False)

    # Start acquisition in a different thread
    thread_adc = threading.Thread(target = adc_acq, daemon = True, args = (ui, ui.progressBar_adcacq, ))
    thread_adc.start()

    threading.Thread(target=ui.set_button_start, args=(thread_adc, ui.pushButton_adcStart, "Start acquisition"), daemon=True).start()

    ui.tabWidget_adc.setCurrentIndex(1)
    ui.pushButton_adcStart.repaint()
    sleep(0.5)
    ui.pushButton_adcStart.setEnabled(True)
    
    for cnv in [canvas_adcAcqHG,canvas_adcAcqLG,canvas_adcChannelHG,canvas_adcChannelLG]:
        cnv.interactive = False

    threading.Thread(target= RT_plot, daemon=True, args=(ui,)).start()

def adc_acq(ui, progressBar: weedgets.WProgressBar):
    global path, progress, nb_acq

    fp = path + "/raw_adc_acq.txt"
    w2 = device.read_word(2)
    
    out = daq(nb_acq, (ui.checkBox_adcSynchroTrigger.isChecked() and (not(ui.checkBox_trig_ext_source.isChecked()))))

    with open(fp, "wb") as f:
        f.write(out)
    clean_plots(ui)
    write_out_file(path + "/readable_adc_acq.txt", ui)
    device.write_word(2, w2[:1] + "1" + w2[3:])
    device.write_word(2, w2[:1] + "0" + w2[3:])

    progressBar.set_progress(0)
    
    for cnv in [canvas_adcAcqHG,canvas_adcAcqLG,canvas_adcChannelHG,canvas_adcChannelLG]:
        cnv.interactive = True

def daq(nb_acq: int, force_trig=False) -> bytes:
    global hg, lg
    hg = [[] for i in range(64)]
    lg = [[] for i in range(64)]

    w2 = device.read_word(2)
    total_nb_acq = 0
    acq = 0
    batch_size = 100
    out = bytes()
    w22 = device.read_word(22)

    while acq < nb_acq:
        acq_in_batch = min(acq + batch_size, nb_acq) - acq
        if event_cancel_adc.is_set():
            total_nb_acq = int(int(device.read_word(29) + device.read_word(28), 2)/(64*4))
            print(f"{total_nb_acq}/{acq_in_batch}")
            if total_nb_acq > 0:
                out += device.read_words(20, total_nb_acq*64*4)
            return out

        device.write_word(21, format(acq_in_batch, '08b'))
        #reset DAQ state machine
        device.write_word(2, w2[:1] + "1" + w2[3:])
        device.write_word(2, w2[:1] + "0" + w2[3:])
        #start DAQ
        device.write_word(2, w2[0] + "1" + w2[2:])
        device.write_word(2, w2[0] + "0" + w2[2:])

        #send software trigger to force DAQ
        if force_trig:
            for j in range(acq_in_batch + 1):
                device.write_word(22, "1" + w22[1:])
                device.write_word(22, "0" + w22[1:])
                sleep(0.001)
                if device.read_word(4)[5] == '1':
                    break
        
        cpt = 10
        w4 = device.read_word(4)
        while w4[5] != '1':
            if event_cancel_adc.is_set():
                total_nb_acq = int(int(device.read_word(29) + device.read_word(28), 2)/(64*4))
                print(f"{total_nb_acq}/{acq_in_batch}")
                if total_nb_acq > 0:
                    out += device.read_words(20, total_nb_acq*64*4)
                return out
            
            cpt -= 1
            sleep(0.1)
            w4 = device.read_word(4)
            total_nb_acq = int(int(device.read_word(29) + device.read_word(28), 2)/(64*4))
            
            if cpt == 0:
                print("w4 nok")
                break

        total_nb_acq = int(int(device.read_word(29) + device.read_word(28), 2)/(64*4))
        print(f"{total_nb_acq}/{acq_in_batch}")
        
        if total_nb_acq > 0:
            out_temp = device.read_words(20, total_nb_acq*64*4)
            out += out_temp
            acq += total_nb_acq

            out_temp = [format(elt, 'x')+'\n' for elt in out_temp]
            ch = 0
            for i in range(0, len(out_temp)-3, 4):
                framelg = out_temp[i][:-1].zfill(2) + out_temp[i+1][:-1].zfill(2)
                framehg = out_temp[i+2][:-1].zfill(2) + out_temp[i+3][:-1].zfill(2)
                framelg = int(framelg, 16)
                framehg = int(framehg, 16)
                lg[ch].append(0.25*framelg)
                hg[ch].append(0.25*framehg)
                if ch == 63 :
                    ch = 0
                else :
                    ch += 1
    return out

# Load previous acquisition to the UI
def load_adc_data(ui, window):
    global nb_acq, path
    fp = ui.get_filepath(window)
    if os.path.isfile(fp) :
        if "raw" in fp:
            nb_acq = os.stat(fp).st_size
            get_hg_lg(fp)
        elif "readable" in fp:
            with open(fp, "r+") as f:
                buf = mmap.mmap(f.fileno(), 0)
                lines = 0
                readline = buf.readline
                while readline():
                    lines += 1
                print(lines-4)
                nb_acq = lines-4
            read_out(fp)
        else :
            print("Invalid file for display.")
            return
        
        path = os.path.dirname(fp)
        clean_plots(ui)

def RT_plot(ui):
    while thread_adc.is_alive():
        sleep(0.2)
        adc_return(ui.spinBox_adcchannel,canvas_adcChannelHG,canvas_adcChannelLG,0)
    clean_plots(ui)

# End of acquisition
def clean_plots(ui):
    clear_cnv(canvas_adcChannelHG)
    clear_cnv(canvas_adcChannelLG)
    clear_cnv(canvas_adcAcqHG)
    clear_cnv(canvas_adcAcqLG)
    ui.label_adcCurrentAcq.setText("Current acquisition : " + path)
    ui.spinBox_adcacq.setMaximum(nb_acq)
    ui.tabWidget_adc.setCurrentIndex(1)
    adc_return(ui.spinBox_adcchannel,canvas_adcChannelHG,canvas_adcChannelLG,0)
    sleep(0.01)
    adc_return(ui.spinBox_adcacq,canvas_adcAcqHG,canvas_adcAcqLG,1)

# Read raw acquisition file
def get_hg_lg(fp):
    global hg, lg
    out = bytes()
    with open(fp, "rb") as f:
        out = f.read()
    out = [format(elt, 'x')+'\n' for elt in out]
    ch = 0
    hg = [[] for i in range(64)]
    lg = [[] for i in range(64)]
    print(f"data length: {len(out)} bytes")
    for i in range(0, len(out)-3, 4):
        framelg = out[i][:-1].zfill(2) + out[i+1][:-1].zfill(2)
        framehg = out[i+2][:-1].zfill(2) + out[i+3][:-1].zfill(2)
        framelg = int(framelg, 16)
        framehg = int(framehg, 16)
        lg[ch].append(0.25*framelg)
        hg[ch].append(0.25*framehg)
        if ch == 63 :
            ch = 0
        else :
            ch += 1

def get_acq_setup(ui):
    type = ui.comboBox_adcTriggerType.currentIndex()
    t = ui.comboBox_adcTriggerType.currentText()
    if type == 0:
        t += ": " + ui.comboBox_adcT1.currentText()
        if ui.comboBox_adcT1.currentIndex() == 3:
            t += ui.lineEdit_T1.text()
    elif type == 1:
        t += ", T1: " + ui.comboBox_adcT1.currentText()
        if ui.comboBox_adcT1.currentIndex() == 3:
            t += " " + ui.lineEdit_T1.text()
        t += ", T2: " + ui.comboBox_adcT2.currentText()
        if ui.comboBox_adcT2.currentIndex() == 3:
            t += " " + ui.lineEdit_T2.text()
        t += ", window width: " + ui.lineEdit_adcWdw.text() + "ns"
    else :
        t += ": " + ui.comboBox_adcT1.currentText()
        if ui.comboBox_adcT1.currentIndex() == 3:
            t += " " + ui.lineEdit_T1.text()
        t += ", window width: " + ui.lineEdit_adcWdw.text() + "ns"
        t += ", nb triggers: " + ui.lineEdit_adcNbTrig.text()
    t += "\nNb acq: " + ui.lineEdit_acqNb.text()
    t += ", Reset_n: "
    t = t + "manual" if ui.checkBox_adcRstn.isChecked() else t + "auto"
    t += ", Acquition trigger: "
    t = t + "external" if ui.checkBox_adcExtTrig.isChecked() else t + "internal"
    t += ", Hold: "
    t = t + "external" if ui.checkBox_adcExtHold.isChecked() else t + "internal"
    if ui.checkBox_adcExtHold.isChecked():
        t += " " + ui.lineEdit_adcHoldDelay.text() + "ns delay"
    return t + "\n"

# Generating output file
def write_out_file(fp, ui):
    f = open(fp, "w+")
    f.write(fp+"\n")  
    f.write(get_acq_setup(ui))
    f.write("#Acq")
    for ch in range(64):
        f.write(f",HG{ch},LG{ch}")
    for i in range(len(hg[0])):
        f.write("\n"+str(i+1))
        for ch in range(64):
            f.write(f",{hg[ch][i]},{lg[ch][i]}")
    f.close()

def read_out(fp):
    global hg, lg
    hg = [[] for i in range(64)]
    lg = [[] for i in range(64)]
    f = open(fp)
    t = f.readlines()
    f.close()
    for row in t[4:]:
        data = row.split(",")
        hg_ = data[1::2]
        lg_ = data[2::2]
        for ch, d in enumerate(hg_):
            hg[ch].append(float(d))
        for ch, d in enumerate(lg_):
            lg[ch].append(float(d))
    print(f"data length: {len(hg[0])}")

# Plot section
def plot(cnvhg, cnvlg, idx, type):
    global hg, lg
    
    start = perf_counter()
    LSB = 0.25

    if len(hg) > 0 and len(hg[0]) > 0:
        ax = cnvhg.figure.axes[0]
        ax.clear()
        for item in ([ax.title, ax.xaxis.label, ax.yaxis.label] + ax.get_xticklabels() + ax.get_yticklabels()):
            item.set_fontsize(10*weedgets.scale)
        if type == 0:
            ax.set_xlabel("High gain charge (mV)")
            ax.set_ylabel("Data count")
            cnvhg.figure.tight_layout()
            hist_bins = int((max(hg[int(idx)]) - min(hg[int(idx)]))/LSB)
            hist_bins = hist_bins if hist_bins > 1 else 1
            # counts, bins, _ = ax.hist(hg[int(idx)], bins=hist_bins)#, histtype='stepfilled')
            counts, bins = np.histogram(np.array(hg[int(idx)]), bins = hist_bins)
            ax.fill_between(bins, np.append(counts,0), step="post")
            ax.set_ylim(bottom=0)
            cnvhg.update_xy(bins[:-1], counts)
        else :
            ax.set_xlabel("Channel")
            ax.set_ylabel("High gain charge (mV)")
            cnvhg.figure.tight_layout()
            x = [i for i in range(65)]
            y = [elt[int(idx-1)] for elt in hg]
            ax.fill_between(x, np.append(y,0), step="post")
            ax.set_ylim(bottom=0)
            cnvhg.update_xy(x, y)
            labels = string.ascii_uppercase[:9]
        # cnvhg.figure.autofmt_xdate()
        cnvhg.draw_idle()
        cnvhg.flush_events()
    if len(lg) > 0 and len(lg[0])>0:
        ax = cnvlg.figure.axes[0]
        ax.clear()
        for item in ([ax.title, ax.xaxis.label, ax.yaxis.label] + ax.get_xticklabels() + ax.get_yticklabels()):
            item.set_fontsize(10*weedgets.scale)
        if type == 0:
            ax.set_xlabel("Low gain charge (mV)")
            ax.set_ylabel("Data count")
            cnvlg.figure.tight_layout()
            hist_bins = int((max(lg[int(idx)]) - min(lg[int(idx)]))/LSB)
            hist_bins = hist_bins if hist_bins > 1 else 1
            # counts, bins, _ = ax.hist(hg[int(idx)], bins=hist_bins)#, histtype='stepfilled')
            counts, bins = np.histogram(np.array(lg[int(idx)]), bins = hist_bins)
            ax.fill_between(bins, np.append(counts,0), step="post")
            ax.set_ylim(bottom=0)
            cnvlg.update_xy(bins[:-1], counts)
        else :
            ax.set_xlabel("Channel")
            ax.set_ylabel("Low gain charge (mV)")
            cnvlg.figure.tight_layout()
            x = [i for i in range(65)]
            y = [elt[int(idx-1)] for elt in lg]
            ax.fill_between(x, np.append(y,0), step="post")
            ax.set_ylim(bottom=0)
            cnvlg.update_xy(x, y)
        # cnvlg.figure.autofmt_xdate()
        cnvlg.draw_idle()
        cnvlg.flush_events()

    stop = perf_counter()

# Interface
def cbx_type_handle(ui):
    ci = ui.comboBox_adcTriggerType.currentIndex()
    if ci == 0:
        set_visible([ui.label_adcT2, ui.comboBox_adcT2, ui.lineEdit_T2, ui.label_adcT2Ind,ui.label_adcWdw, ui.lineEdit_adcWdw, ui.label_adcNbTrig, ui.lineEdit_adcNbTrig], False)
        set_visible([ui.label_adcT1, ui.comboBox_adcT1])
        set_visible([ui.lineEdit_T1, ui.label_adcT1Ind], ui.comboBox_adcT1.currentIndex() == 3)
    elif ci == 1:
        set_visible([ui.label_adcNbTrig, ui.lineEdit_adcNbTrig], False)
        set_visible([ui.label_adcT1, ui.comboBox_adcT1, ui.label_adcT2, ui.comboBox_adcT2, ui.label_adcWdw, ui.lineEdit_adcWdw])
        set_visible([ui.lineEdit_T1, ui.label_adcT1Ind], ui.comboBox_adcT1.currentIndex() == 3)
        set_visible([ui.lineEdit_T2, ui.label_adcT2Ind], ui.comboBox_adcT2.currentIndex() == 3)
    else :
        set_visible([ui.label_adcT1, ui.comboBox_adcT1, ui.lineEdit_T1, ui.label_adcT1Ind, ui.label_adcT2, ui.comboBox_adcT2, ui.lineEdit_T2, ui.label_adcT2Ind], False)
        set_visible([ui.label_adcWdw, ui.lineEdit_adcWdw, ui.label_adcNbTrig, ui.lineEdit_adcNbTrig])

def clear_cnv(cnv):
    cnv.figure.axes[0].clear()
    cnv.draw_idle()
    cnv.flush_events()

def set_invisible(l,b = True) : 
    if not isinstance(l, (list, tuple)):
        l = [l]
    for e in l:
        e.setVisible(not(b))     

def set_visible(l, b  = True):
    if not isinstance(l, (list, tuple)):
        l = [l]
    for e in l:
        e.setVisible(b)

def adc_return(le, cnvhg, cnvlg, type = 0):
    idx = le.value()
    plot(cnvhg, cnvlg, idx, type)
    
def hold_ext_source(state):
    w7 = device.read_word(7)
    device.write_word(7, w7[:7] + str(int(state)))
    w7 = device.read_word(7)
    print(w7)

def trig_ext_source(state):
    w7 = device.read_word(7)
    device.write_word(7, w7[:6] + str(int(state)) + w7[7])
    w7 = device.read_word(7)
    print(w7)    