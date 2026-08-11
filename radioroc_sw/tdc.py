# Standard libraries
import math
import os
import tempfile
import threading
import time
import shutil
import pathlib

# 3rd party packages
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
import numpy as np
from qtpy import QtCore, QtWidgets
import ftd2xx as ftd
import serial

# Local sources
import uiroc.device as device
import uiroc.i2c as i2c
import uiroc.weedgets as weedgets

# Classes
# Holds the tot list per channel
class Channel:
    def __init__(self, id, cluster_id):
        self.id = id
        self.cluster_id = cluster_id
        self.tots = []
    def add(self, tot_cpt):
         self.tots.append(1600*tot_cpt)

# Links the TOA to the TOTs of the same event
class Event:
    def __init__(self, *args):
        # Initialize with raw fine time and coarse time count
        if len(args) == 3:
            self.toa_f = args[0]
            self.toa_c = args[1]
            self.toa = 0
            self.tots = args[2]
        # Initialize with calibrated toa value (when loading the output file)
        else:
            self.toa_f = 0
            self.toa_c = 0
            self.toa = args[0]
            self.tots = args[1]

# Holds the event list per channel cluster and the cluster's toa calibration caracteristic
class Cluster:
    def __init__(self, id):
        self.id = id
        self.carac = []
        self.evts = []
    def add(self, *args):
        self.evts.append(Event(*args))
    def remove(self, idx):
        self.evts.pop(idx)
    # The toa caracteristic can be saved by right clicking on a measurement 
    def save_carac(self):
        dir = os.getenv('APPDATA') + "/Weeroc/Radioroc/tdc_calibration/"
        fp = dir + device.brd_id + ".txt"
        t = calibrated_time([event.toa_f for event in self.evts], 256)
        if os.path.exists(fp):
            f = open(fp)
            c = f.readlines()
            f.close()
        else :
            if not os.path.exists(dir):
                os.makedirs(dir)
            c = []
            for i in range(4):
                c.append("#Cluster " + str(i) + "\n")
                c.append("bin | calibrated time\n")
                for i in range(256):
                    c.append("0 0\n")
        for i in range(256):
            c[258*self.id+2+i] = str(i) + " " + str(t[i]) + "\n"
        f = open(fp, 'w+')
        f.writelines(c)
        f.close()
    # Fills the carac object from the calibration file
    def set_carac(self):
        dir = os.getenv('APPDATA') + "/Weeroc/Radioroc/tdc_calibration/"
        fp = dir + str(device.brd_id) + ".txt"
        if os.path.exists(fp):
            f = open(fp)
            c = f.readlines()
            f.close()
            for j in range(256):
                self.carac.append(float(c[258*self.id+j+2].split(" ")[1]))
        else :
            print("Caracteristics not saved yet")
            return []
    def set_toas(self):
        if len(self.carac) == 256 :
            for event in self.evts:
                event.toa =  4000*event.toa_c - self.carac[event.toa_f]

# Functions
# UI initialization
canvas_tdcHitTot = weedgets.WFigureCanvas(Figure())
canvas_tdcToa = weedgets.WFigureCanvas(Figure(), True)
canvas_tdcTot = weedgets.WFigureCanvas(Figure(constrained_layout=True), True)

def init(ui, window):

    ui.init_canvas(canvas_tdcHitTot, ui.widget_tdcHitTot)
    ui.init_canvas(canvas_tdcToa, ui.widget_tdcToa)
    ui.init_canvas(canvas_tdcTot, ui.widget_tdcTot)

    ui.widget_tdcToa.enterEvent = ui.me
    ui.widget_tdcToa.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
    ui.widget_tdcToa.customContextMenuRequested.connect(ui.show_cm)
    ui.cm = QtWidgets.QMenu(ui.widget_tdcToa)

    ui.pushButton_tdcStart.clicked.connect(lambda: start_tdc(ui))
    ui.pushButton_tdcPath.clicked.connect(lambda: ui.set_savepathdir(ui.lineEdit_tdcPath))
    ui.pushButton_tdcLoad.clicked.connect(lambda: load_tdc(ui, window))
    ui.pushButton_loadMapping.clicked.connect(lambda: read_mapping(window))
    ui.comboBox_tdcToa.activated.connect(lambda: switch_toa(ui))
    ui.label_tdcCurrentAcq.setText("")
    ui.lineEdit_tdcTot.setEnabled(False)

    dr = os.getenv('APPDATA') + "\\Weeroc\\Radioroc\\tdc_calibration"
    if not os.path.exists(dr):
        os.makedirs(dr)
        shutil.copytree("tdc_calibration", dr, dirs_exist_ok = True)


# Acquisition
thd_tdc = threading.Thread()
stop = False
def start_tdc(ui):
    global thd_tdc, stop
    if thd_tdc.is_alive():
        end_acq(ui.pushButton_tdcStart, ui.progressBar_tdc)
        return
    stop = False
    # ui.pushButton_tdcStart.setStyleSheet("QPushButton{background-color: rgb(2,65,103);color: white;border: 0px}\n"
    #     "QPushButton:hover{background-color: rgb(27,90,128);color: white;border: 0px}")
    ui.pushButton_tdcStart.setText("Stop acquisition")
    if ui.comboBox_tdcAcq.currentIndex() == 2:
        channel_sweep(ui)
    else :
        # Inject in channel
        wd = i2c.read_register(13, 7)
        i2c.write_register(13, 7, wd[:3] + "1" + wd[4:])
        thd_tdc = threading.Thread(target = tdc_acq, daemon = True, args = (ui, ))
        thd_tdc.start()
        stop_condition(ui)

ch = [Channel(id, 0) for id in range(64)]
#cl = [Cluster(id) for id in range(4)]
cl = Cluster(0)
ready = False
def tdc_acq(ui):
    global cptBytes, ready, ch, cl
    ready = False
    fpb = tempfile.gettempdir() + "\\rawAcquisition.bin"
    fpt = tempfile.gettempdir() + "\\time.bin"
    fp = ui.lineEdit_tdcPath.text()
    fp = tempfile.gettempdir() if fp == "" else fp
    fp += "\\TDC_" + time.strftime("%Y%m%d-%H%M%S")
    if not os.path.exists(fp): os.makedirs(fp)
    # Acquisition
    t = acq(fpb)
    # Display heat maps
    with open(fpb, "rb") as f:
        readData = f.read(cptBytes)
    cptBytes = 0
    ch, cl = read_raw(readData)
    # heatMap([e.evts for e in cl], canvas_tdcHitToa)
    # heatMap([e.tots for e in ch], canvas_tdcHitTot, cl = True)
    print(len(ch[24].tots))
    if hexa: hexaHeatMap([len(e.tots) for e in ch], canvas_tdcHitTot)
    else: heatMap([e.tots for e in ch], canvas_tdcHitTot, cl = True)
    tdc_refresh_acq(ui, fp)
    #Compute calibrated TOA
    # for cid in range(4):
    #         cl[int(cid)].set_carac()
    #         cl[int(cid)].set_toas()
    cl.set_carac()
    cl.set_toas()
    # Save data
    with open(fp + "\\raw_tdc_acq.txt", "w+") as f:
        f.writelines([format(elt, '#04x')[2:] + "\n" for elt in readData])
    write_out_file(fp + "\\readable_tdc_acq.txt", ui)
    i2c.df_i2c.to_csv(fp + "\\sc.txt", sep=',', index=False)
    ready = True

cptBytes = 0
def acq(fp):
    global cptBytes
    t = []
    wd = device.read_word(2)
    # Reset
    device.write_bit(2, 2, "1")
    device.write_bit(2, 2, "0")
    # Clear stream fifo
    device.write_word(44, "10000000")
    device.write_word(44, "00000011")
    # Enable
    device.write_word(2, wd[:7] + "1")
    with open(fp, "wb") as f:
        while not stop:
            ret = bytearray()
            while len(ret) == 0 and not stop:
                ret = getReceivedAcquisition()
            f.write(ret)
            t.append(time.time())
            cptBytes += len(ret)
        device.write_word(2, wd[:7] + "0")
        remaning_bytes = device.usb_get_status()
        if remaning_bytes > 0 :
            f.write(device.read_ex(remaning_bytes))
    if device.read_word(41)[4] == '1':
        print("FIFO stream overflow")
    device.write_word(44, "10000000")
    device.write_word(44, "00000000")
    return t

def getReceivedAcquisition():
    nbAcq = 0
    ret = bytearray()
    while device.usb_get_status() > 519 and nbAcq < 32768:
        bytes = device.read_ex(520)
        ret += bytes
        nbAcq += len(bytes)
    return ret


# Loading a TDC raw or output file to the interface
def load_tdc(ui, window):
    ui.pushButton_tdcStart.setText("Displaying...")
    fp = ui.get_filepath(window)
    threading.Thread(target = load, args = (ui, fp, )).start()

def load(ui, fp):
    global ch, cl
    if os.path.isfile(fp) :
        if "raw" in fp:
            try: ch, cl = read_raw_file(fp)
            except: 
                print("Invalid file for TDC display.")
                ui.pushButton_tdcStart.setText("Start acquisition")
                return
            # for cid in range(4):
            #     cl[int(cid)].set_carac()
            #     cl[int(cid)].set_toas()
            cl.set_carac()
            cl.set_toas()
        elif "readable" in fp:
            try: ch, cl = read_out(fp)
            except: 
                print("Invalid file for TDC display.")
                ui.pushButton_tdcStart.setText("Start acquisition")
                return
            cl.set_carac()
            cl.set_toas()
        else :
            print("Invalid file for TDC display.")
            return
        #heatMap([e.evts for e in cl], canvas_tdcHitToa)
        if hexa: hexaHeatMap([len(e.tots) for e in ch], canvas_tdcHitTot)
        else: heatMap([e.tots for e in ch], canvas_tdcHitTot, cl = True)
        tdc_refresh_acq(ui, fp)
        ui.pushButton_tdcStart.setText("Start acquisition")

# Reading raw buffer and raw file
def read_raw(data):
    ch = [Channel(id, 0) for id in range(64)]
    #cl = [Cluster(id) for id in range(4)]
    cl = Cluster(0)
    cptBytes = 0
    frameb = ""
    cid, ct, ft = 0, 0, 0
    tots = []
    for d in data:
        if cptBytes < 1: #3
            frameb = format(d, '#010b')[2:] + frameb
            cptBytes += 1
        else :
            frameb = format(d, '#010b')[2:] + frameb
            if frameb[0] == '0':
                id = int(frameb[1:7], 2)
                tot = int(frameb[7:], 2) #7:16
                #ch[16*(3-cid)+id].add(tot)
                ch[id].add(tot)
                #tots.append([16*(3-cid)+id, 1600*tot])
                tots.append([id, 1600*tot])
            else :
                #cl[cid].add(ft, ct, tots)
                cl.add(ft, ct, tots)
                tots = []
                #cid = int(frameb[2:4], 2)
                ct = int(frameb[1:8], 2) #4:20
                ft = int(frameb[8:], 2) #20:28
            cptBytes = 0
            frameb = ""
    #cl[cid].add(ft, ct, tots)
    cl.add(ft, ct, tots)
    #cl[0].remove(0)
    cl.remove(0)
    return ch, cl

def read_raw_file(fp):
    ch = [Channel(id, 0) for id in range(64)]
    #cl = [Cluster(id) for id in range(4)]
    cl = Cluster(0)
    cptBytes = 0
    frame = ""
    cid, ct, ft = 0, 0, 0
    tots = []
    f = open(fp, "r")
    for line in f:
        if cptBytes < 1:
            frame = line.rstrip("\n") + frame
            cptBytes += 1
        else :
            frame = line.rstrip("\n") + frame
            frameb = toBin(frame)
            if frameb[0] == '0':
                id = int(frameb[1:7], 2)
                tot = int(frameb[7:], 2) #7:16
                #ch[16*(3-cid)+id].add(tot)
                ch[id].add(tot)
                #tots.append([16*(3-cid)+id, 1600*tot])
                tots.append([id, 1600*tot])
            else :
                #cl[cid].add(ft, ct, tots)
                cl.add(ft, ct, tots)
                tots = []
                #cid = int(frameb[2:4], 2)
                ct = int(frameb[1:8], 2)
                ft = int(frameb[8:], 2)
            cptBytes = 0
            frame = ""
    #cl[cid].add(ft, ct, tots)
    cl.add(ft, ct, tot)
    #cl[0].remove(0)
    cl.remove(0)
    f.close()
    return ch, cl

def toBin(hex):
    hex2bin = { '0': "0000", '1': "0001", '2': "0010", '3': "0011",
            '4': "0100", '5': "0101", '6': "0110", '7': "0111",
            '8': "1000", '9': "1001", 'a': "1010", 'b': "1011",
            'c': "1100", 'd': "1101", 'e': "1110", 'f': "1111"}
    bin = ""
    for char in hex:
        bin += hex2bin[char]
    return bin

# Reading output file
def read_out(fp):
    ch = [Channel(id, 0) for id in range(64)]
    #cl = [Cluster(id) for id in range(4)]
    cl = Cluster(0)
    f = open(fp, "r")
    t = f.readlines()
    f.close()
    prev_evt, evt = 0, 0
    tots = []
    for line in t[3:]:
        l = line.split(",")
        ch[int(l[2])].tots.append(float(l[3]))
        prev_evt = evt
        evt = int(l[0])
        if evt != prev_evt:
            cl.add(float(l[1]), tots)
            tots = []
        else :
            tots.append([int(l[2]), float(l[3])])
    return ch, cl

def get_acq_setup(ui):
    t = ui.comboBox_tdcAcq.currentText() + ": " + ui.lineEdit_tdcAcq.text()
    return t + "\n"
# Generating output file
def write_out_file(fp, ui):
    f = open(fp, "w+")
    f.write(fp+"\n")  
    f.write(get_acq_setup(ui))
    f.write("Event ID, TOA(ps), Channel, TOT(ps)\n")
    cpt_evts = 0
    #for cluster in cl:
        #cluster.set_carac()
        #cluster.set_toas()
    for event in cl.evts:
        for id, tot in event.tots:
            f.write(str(cpt_evts) + "," + str(event.toa) + "," + str(id) + "," + str(tot) + "\n")
        cpt_evts += 1
    f.close()

# Calibration
def save_carac(le):
    global ch, cl
    cid = line_edit_handle(le.text(), 0, 3)
    #cl[int(cid)].save_carac()
    cl.save_carac()

def calibrated_time(ft, line_length):
    N = len(ft)
    t = []
    sumN = 0
    for i in range(line_length):
        Ni = ft.count(i)
        t.append((sumN + Ni/2)*4000/N)
        sumN += Ni
    return t

# Displays
def heatMap(t, cnv, cl = False):
    l = []
    id = []
    s = len(t)
    sq = int(math.sqrt(s))
    print(len(mapping), len(t))
    for i in range(s):
        id.append(mapping[i])
        l.append(len(t[mapping[i]]))
    x = np.array((l))
    data=x.reshape(sq,sq)
    ax = cnv.figure.axes[0]
    if len(ax.images) > 0: ax.images[-1].colorbar.remove()
    if len(ax.collections) > 0: ax.collections[-1].colorbar.remove()
    ax.clear()
    im = ax.imshow(data, interpolation = "nearest")
    cb = cnv.figure.colorbar(im)
    ax.axis('off')
    for i in range(sq):
        for j in range(sq):
            ax.annotate(str(id[sq*i+j]), xy=(j, i),
                        ha='center', va='bottom', color='white', size = 10)
            if cl :
                ax.annotate(str(cluster(id[sq*i+j])), xy = (j, i), ha = 'center', va = 'top', color='white', size = 6)
    cnv.figure.tight_layout()
    cnv.draw_idle()
    cnv.flush_events()

def hexaHeatMap(t, cnv):
    dx = 1.875*2
    dy = 3.25
    X = [-2*dx, -dx, 0, dx, 2*dx]
    Y = [4*dy for i in range(5)]
    X += [-5*dx/2, -3*dx/2, -dx/2, dx/2, 3*dx/2, 5*dx/2]
    Y += [3*dy for i in range(6)]
    X += [-3*dx, -2*dx, -dx, 0, dx, 2*dx, 3*dx]
    Y += [2*dy for i in range(7)]
    X += [-7*dx/2, -5*dx/2, -3*dx/2, -dx/2, dx/2, 3*dx/2, 5*dx/2, 7*dx/2]
    Y += [dy for i in range(8)]
    X += [-4*dx, -3*dx, -2*dx, -dx, 0, dx, 2*dx, 3*dx, 4*dx]
    Y += [0 for i in range(9)]
    X += [-7*dx/2, -5*dx/2, -3*dx/2, -dx/2, dx/2, 3*dx/2, 5*dx/2, 7*dx/2]
    Y += [-dy for i in range(8)]
    X += [-3*dx, -2*dx, -dx, 0, dx, 2*dx, 3*dx]
    Y += [-2*dy for i in range(7)]
    X += [-5*dx/2, -3*dx/2, -dx/2, dx/2, 3*dx/2, 5*dx/2]
    Y += [-3*dy for i in range(6)]
    X += [-2*dx, -dx, 0, dx, 2*dx]
    Y += [-4*dy for i in range(5)]
    X = np.array(X)
    Y = np.array(Y)
    C = np.array([t[m] for m in mapping])
    ax = cnv.figure.axes[0]
    if len(ax.images) > 0: ax.images[-1].colorbar.remove()
    if len(ax.collections) > 0: ax.collections[-1].colorbar.remove()
    ax.clear()
    im = ax.hexbin(X, Y, C=C, gridsize=8)
    ax.set_aspect(0.8)
    ax.set(xlim=(X.min()-2, X.max()+2,), ylim=(Y.min()-2, Y.max()+2))
    ax.axis(False)
    for i in range(61):
        ax.annotate(str(mapping[i]), xy = (X[i], Y[i]), ha = 'center', va = 'top', color = 'white', size = 6)
    cb = cnv.figure.colorbar(im)
    cnv.draw_idle()
    cnv.flush_events()

#mapping = [i for i in range(64)]
mapping = [58, 60, 57, 59, 63, 
           56, 50, 62, 49, 61, 55, 
           48, 42, 52, 54, 51, 53, 47, 
           40, 36, 44, 46, 41, 43, 45, 39, 
           34, 30, 38, 28, 33, 35, 31, 37, 27, 
           32, 24, 22, 20, 25, 23, 29, 19, 
           26, 16, 14, 17, 15, 21, 11, 
           18, 8, 12, 9, 13, 3, 
           10, 6, 4, 7, 5]
hexa = True
def read_mapping(window):
    global mapping, hexa
    home_dir = str(pathlib.Path.home())
    filename = QtWidgets.QFileDialog.getOpenFileName(window, 'Open file', home_dir, "CSV files (*.csv)")
    if filename[0]:
        f = open(filename[0])
        lines = f.readlines()
        f.close()
        len_map = len(lines[3:])
        mapping = [0 for i in range(len_map)]
        for line in lines[3:]:
            chSiPM, conn = line.split(";")
            mapping[int(chSiPM)-1] = int(conn)
        if len_map == 61: hexa = True 
        else: hexa = False
    if hexa: hexaHeatMap([len(e.tots) for e in ch], canvas_tdcHitTot)
    else: heatMap([e.tots for e in ch], canvas_tdcHitTot, cl = True)

def cluster(ch):
    if ch > 47:
        return 0
    elif ch > 31:
        return 1
    elif ch > 15:
        return 2
    return 3

def find_common_values(data, multiplier=3.0):
    median = np.median(data)
    mad = np.median(np.abs(data - median))
    threshold = multiplier * mad
    common_values = [value for value in data if abs(value - median) <= threshold]
    return common_values

def switch_toa(ui):
    global cl 
    ax = canvas_tdcToa.figure.axes[0]
    ax.clear()
    ci = ui.comboBox_tdcToa.currentIndex()
    if ci == 0:
        #t = [event.toa for event in cl[int(cid)].evts]
        t = [event.toa for event in cl.evts]
        if len(t) > 0:
            #t = [(t[i+1] - t[i])%65536 for i in range(len(t)-1)]
            t_out = []
            for i in range(len(t)-1):
                diff = t[i+1] - t[i]
                if diff > 0:
                    t_out.append(diff)
                else :
                    t_out.append(diff + 4000*(2**7-1))

            new_t = find_common_values(t_out)
            mx = max(new_t)
            mn = min(new_t)
            hist_bins = int((mx-mn)*256/4000)
            hist_bins = hist_bins if hist_bins > 0 else 1

            counts, bins, _ = ax.hist(new_t, bins = hist_bins)
            # rect = []
            # for count, bin_left, bin_right in zip(counts, bins[:-1], bins[1:]):
            #     rectangle = Rectangle((bin_left, 0), bin_right - bin_left, count, alpha=0.5)
            #     rect.append(rectangle)
            # canvas_tdcToa.bars = rect
            # canvas_tdcToa.y = counts
            # canvas_tdcToa.x = bins[:-1]
            ax.set_xlabel("TOA (ps)")
        ax.set_title("TOA difference histogram (ps)")
            
    elif ci == 1:
        #t = [event.toa for event in cl[int(cid)].evts]
        t = [event.toa for event in cl.evts]
        ax.plot(t, '.-')
        ax.set_xlabel("Sample")
        ax.set_ylabel("TOA (ps)")
        ax.set_title("TOA (ps)")
    elif ci == 2:
        #ax.plot([event.toa_f for event in cl[int(cid)].evts], ',')
        ax.plot([event.toa_f for event in cl.evts], ',')
        ax.set_xlabel("Sample")
        ax.set_ylabel("Fine value")
        ax.set_title("Uncalibrated fine value")
    elif ci == 3:
        #ax.plot([event.toa_c for event in cl[int(cid)].evts])
        ax.plot([event.toa_c for event in cl.evts])
        ax.set_xlabel("Sample")
        ax.set_ylabel("Coarse count")
        ax.set_title("Coarse count")
    canvas_tdcToa.figure.tight_layout()
    canvas_tdcToa.draw_idle()
    canvas_tdcToa.flush_events()
    toolbar = ui.widget_tdcToa.findChildren(NavigationToolbar2QT)
    if len(toolbar) > 0: toolbar[0].update()

def plot_tot(le):
    global ch
    mn = 3 if hexa else 0
    channel = line_edit_handle(le.text(), mn, 63)
    le.setText(channel)
    le.setStyleSheet("")
    le.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
    ax = canvas_tdcTot.figure.axes[0]
    ax.clear()
    tots = ch[int(channel)].tots
    if len(tots) > 0:
        hist_bins = int((max(tots)-min(tots))/1600) 
        hist_bins = hist_bins if hist_bins>0 else 1
        counts, bins, _ = ax.hist(tots, bins = hist_bins)
        rect = []
        for count, bin_left, bin_right in zip(counts, bins[:-1], bins[1:]):
            rectangle = Rectangle((bin_left, 0), bin_right - bin_left, count, alpha=0.5)
            rect.append(rectangle)
        canvas_tdcTot.bars = rect
        canvas_tdcTot.y = counts
        canvas_tdcTot.x = bins[:-1]
        ax.set_ylabel("Count")
        ax.set_xlabel("TOT (ps)")
    ax.set_title("Channel " + channel + " tot (ps)")
    canvas_tdcTot.draw_idle()
    canvas_tdcTot.flush_events()

# Interface handle
def tdc_refresh_acq(ui, fp):
    ui.label_tdcCurrentAcq.setText("Current acquisition : " + fp)
    ui.lineEdit_tdcTot.setEnabled(True)
    canvas_tdcToa.figure.axes[0].clear()
    canvas_tdcToa.draw_idle()
    canvas_tdcToa.flush_events()
    canvas_tdcTot.figure.axes[0].clear()
    canvas_tdcTot.draw_idle()
    canvas_tdcTot.flush_events()
    # ui.pushButton_tdcStart.setStyleSheet("QPushButton{background-color: rgb(0,121,144);color: white;border: 0px}\n"
    # "QPushButton:hover{background-color: rgb(25,146,169);color: white;border: 0px}")
    ui.pushButton_tdcStart.setText("Start acquisition")

def line_edit_handle(txt, mn, mx):
    if txt.isdigit():
        nb = int(txt)
        if nb > mx:
            nb = mx
        elif nb < mn:
            nb = mn
        return str(nb) 
    return "0"

# End of acquisition handle
def stop_condition(ui):
    global cnt
    text = ui.lineEdit_tdcAcq.text()
    # Check when specified duration is reached
    if ui.comboBox_tdcAcq.currentIndex() == 0: 
        duration = 3
        if "ms" in text:
            txt = text.replace("ms", "")
            if text.isdigit:
                duration = int(txt)
        elif "s" in text:
            txt = text.replace("s", "")
            if text.isdigit:
                duration = 1000*int(txt)
        elif "m" in text:
            txt = text.replace("m", "")
            if text.isdigit:
                duration = 60000*int(txt)
        cnt = 0
        QtCore.QTimer.singleShot(duration, lambda: end_acq(ui.pushButton_tdcStart, ui.progressBar_tdc))
        update_pg(ui.progressBar_tdc, duration/200)
        return
    # Or when byte count is highen than target
    maxCb = 512
    if text.isdigit() and int(text) > 0:
        maxCb = int(text)*256
    check_cptBytes(maxCb, ui.pushButton_tdcStart, ui.progressBar_tdc)

# Called when specified time ellapsed
def end_acq(pb, pg):
    global stop
    pg.setValue(100)
    pb.setText("Displaying...")
    stop = True
    QtCore.QTimer.singleShot(200, lambda: check_ready(pb, pg))

# Checks periodically if plotting ended
def check_ready(pb, pg):
    global thd_tdc
    if not ready:
        QtCore.QTimer.singleShot(200, lambda: check_ready(pb, pg))
    else:
        thd_tdc.join()
        pb.setText("Start acquisition")
        pg.setValue(0)

# Checks periodically the byte count
def check_cptBytes(max_cptBytes, pb, pg):
    pg.setValue(int(cptBytes * 100 / max_cptBytes))
    if (cptBytes >= max_cptBytes) or stop:
        end_acq(pb, pg)
        return
    QtCore.QTimer.singleShot(200, lambda: check_cptBytes(max_cptBytes, pb, pg))

# Progress bar update
cnt = 0
def update_pg(pg, maxcnt):
    global cnt
    if stop :
        return
    pg.setValue(int(cnt*100/maxcnt))
    cnt += 1
    QtCore.QTimer.singleShot(200, lambda: update_pg(pg, maxcnt))


def channel_sweep(ui):
    global cptBytes
    fpb = tempfile.gettempdir() + "\\rawAcquisition.bin"
    fout = open(tempfile.gettempdir() + "/ch_sweep.txt", 'w+')
    ui.mask(True, 4)
    ui.mask(True, 4, sub = 7)
    for channel in range(64):
        print(channel)
        # Unmask curent channel
        wd6 = i2c.read_register(channel, 6)
        i2c.write_register(channel, 6, wd6[:3] + "1" + wd6[4:])
        # Inject in channel
        wd7 = i2c.read_register(channel, 7)
        i2c.write_register(channel, 7, wd7[:3] + "1" + wd7[4:])
        # Set trigger output
        device.write_word(5, format(channel, '#010b')[2:])
        time.sleep(0.1)
        acq_fixed(fpb, 10)
        with open(fpb, "rb") as f:
            readData = f.read(cptBytes)
        ch, cl = read_raw(readData)
        fout.write(str(channel) + "\n") 
        cpt_evts = 0
        for event in cl.evts:
            for id, tot in event.tots:
                fout.write(str(cpt_evts) + "," + str(event.toa) + "," + str(id) + "," + str(tot) + "\n")
            cpt_evts += 1
        cptBytes = 0
        # Mask curent channel
        i2c.write_register(channel, 6, wd6[:3] + "0" + wd6[4:])
        # Stop injecting in channel
        i2c.write_register(channel, 7, wd7[:3] + "0" + wd7[4:])
    fout.close()
    print("END")

def acq_fixed(fp, cptBytesMax):
    global cptBytes
    wd = device.read_word(2)
    # Reset
    device.write_bit(2, 2, "1")
    device.write_bit(2, 2, "0")
    # Clear stream fifo
    device.write_word(44, "10000000")
    device.write_word(44, "00000011")
    # Enable
    device.write_word(2, wd[:7] + "1")
    with open(fp, "wb") as f:
        while not stop and cptBytes < cptBytesMax:
            ret = bytearray()
            while len(ret) == 0 and cptBytes < cptBytesMax:
                ret = getReceivedAcquisition()
            f.write(ret)
            cptBytes += len(ret)
        device.write_word(2, wd[:7] + "0")
        time.sleep(0.1)
        remaning_bytes = device.usb_get_status()
        if remaning_bytes > 0 :
            f.write(device.read_ex(remaning_bytes))
    if device.read_word(41)[4] == '1':
        print("FIFO stream overflow")
    device.write_word(44, "10000000")
    device.write_word(44, "00000000")