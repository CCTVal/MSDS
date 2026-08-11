import socket
import serial

IP_ADDRESS  : str = "192.168.1.10"  # doit etre saisie ou auto 
IP_PORT     : int = 40200
SERIAL_PORT : str = "COM4"  #doit etre automatique ou saisie 
SERIAL_BAUD : int = 115200
ETHERNET_PACKET_SIZE : int = 512

sock = None
ser = None

connect_status = 1
status_message = ""

#def initialize(self) -> None :
#    self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
#    #self.sock.setblocking(0)
#    self.ser = serial.Serial(SERIAL_PORT, SERIAL_BAUD, timeout=1)
#    return

# Ethernet methods
def connect(serial_port = "COM4") -> None :
    global sock, ser, connect_status
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        ser = serial.Serial(SERIAL_PORT, SERIAL_BAUD, timeout=1)
        connect_status = 0
        print("connect ok")
        return 0
    except Exception as e:
        sock = None
        ser = None
        connect_status = 1
        return 4

def sendto(ba) -> None :
    sock.sendto(ba, (IP_ADDRESS, IP_PORT))
    return

def recvfrom() :
    return sock.recvfrom(ETHERNET_PACKET_SIZE)

# Serial methods
def readline() :
    return ser.readline()

def read_all() :
    return ser.read_all()

def write(data) :
    r = ser.write(data)
    return r

def read_word(x):
    if ser.is_open: return "00000001"
    else: return "00000000"
