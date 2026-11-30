import socket
from scapy.all import AsyncSniffer, IP, TCP, UDP, get_if_list
import threading
import time as tm
import datetime

SETTING_TIMEOUT = 20
class TCP_IP:
    def __init__(self, callback):
        self.callback = callback
        self.sniffer = None

    def pkt_callback(self, pkt):
        if IP not in pkt:
            return

        ip = pkt[IP]

        if TCP in pkt:
            transport = pkt[TCP]
            protocol = "TCP"
            flags = str(transport.flags)

        elif UDP in pkt:
            transport = pkt[UDP]
            protocol = "UDP"
            flags = None

        else:
            return

        self.callback({
            "protocol": protocol,
            "src_ip": ip.src,
            "dst_ip": ip.dst,
            "src_port": transport.sport,
            "dst_port": transport.dport,
            "payload": bytes(transport.payload),
            "flags": flags,
            "time":datetime.datetime.now(),
        })

    def start(self, interface=None):
        if self.sniffer is not None and self.sniffer.running:
            return

        if interface is None:
            interface = get_if_list()

        self.sniffer = AsyncSniffer(
            iface=interface,
            prn=self.pkt_callback,
            store=False
        )

        self.sniffer.start()

    def stop(self):
        if self.sniffer is not None and self.sniffer.running:
            self.sniffer.stop()

def _my_ipaddres():
    try:
        host_name = socket.gethostname()
        print(host_name)
        return socket.gethostbyname(host_name)
    except socket.gaierror as e:
        return False
def get_outbound_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception as e:
        return False
        
    finally:
        s.close()

class Flow:
    def __init__(self):
        self.flow_index = []
        self.flow_storg = []
        self.end_flow = []
        self.thread = threading.Thread(target=self._timeout_worker,daemon=True)
        self.stop_event = threading.Event()
        self.thread.start()
        # self.callback = callback
    def _format(self,data):
        self.connect(
            size = len(data["payload"]),
            flag=data['flags'],
            time=data["time"],
            data=data["payload"],
            protocol=data["protocol"],
            source_ip=data["src_ip"],
            destination_ip=data["dst_ip"],
            source_port=data["src_port"],
            destination_port=data["dst_port"]
        )
    def _end_flow_format(
            self,
            type_end,
            flow
    ):
        time_start_flow = flow[0]['time']
        time_end_flow = flow[-1]["time"]
        size_flow_in = sum((x['size'] if x["direction"]=="IN" else 0) for x in flow)
        size_flow_out = sum((x['size'] if x["direction"]=="OUT" else 0) for x in flow)
        self.end_flow.append({
            "type_end":type_end,
            "time_start":time_start_flow,
            "time_end":time_end_flow,
            "size_in":size_flow_in,
            "size_out":size_flow_out,
            "s_ip":flow[0]["source_ip"],
            "d_ip":flow[0]["destination_ip"],
            's_pt':flow[0]["source_port"],
            "d_pt":flow[0]["destination_port"],
            "end_flag":flow[-1]["flag"],
            "protocol":flow[-1]["protocol"]
        })
        index = self.flow_storg.index(flow)
        self.flow_storg.remove(flow)
        self.flow_index.pop(index)
        # self.callback()

    def _timeout_worker(self):
        while not self.stop_event.is_set():
            for flow in self.flow_storg:
                if tm.monotonic()-float(flow[-1]["timemonotonic"])>SETTING_TIMEOUT:
                    print("timeout")
                    self._end_flow_format('TIMEOUT',flow)
                elif str(flow[-1]["flag"]).count('R')>=1:
                    self._end_flow_format("RESET",flow)
                elif flow[-1]["protocol"]=="UDP":
                    self._end_flow_format("UDP",flow)
                if len(flow)!=1:
                    lenflag = ''
                    for pac in flow:
                        lenflag+=pac["flag"]
                    if lenflag.count('FAFA')==1 or lenflag.count("FFA")==1:
                        self._end_flow_format("FIN",flow)

            self.stop_event.wait(1)
    def connect(
            self,
            size:int = 0,
            time:str = None,
            flag:str = None,
            data:str = None,
            protocol:str = None,
            source_ip:str = None,
            destination_ip:str = None,
            source_port:str = None,
            destination_port:str = None
                ):
        
        _index = [protocol,source_ip,source_port,destination_ip,destination_port]
        _revers_index = [protocol,destination_ip,destination_port,source_ip,source_port]
        data_flow = {
            "size":size,
            "time":time,
            "flag":flag,
            "data":data,
            "protocol":protocol,
            "source_ip":source_ip,
            "destination_ip":destination_ip,         
            "source_port":source_port,
            "destination_port":destination_port,
            "timemonotonic":tm.monotonic(),
            "direction":None
        }

        if (_index in self.flow_index):
            count = self.flow_index.index(_index)
            self.flow_storg[count].append(data_flow)
            data_flow["direction"]='IN'
            print("ADDEND")
        elif (_revers_index in self.flow_index):
            count = self.flow_index.index(_revers_index)
            self.flow_storg[count].append(data_flow)   
            data_flow["direction"]="OUT"    
            print("ADDEND")         
        else:
            self.flow_index.append(_index)
            self.flow_storg.append([data_flow])
            data_flow["direction"]="IN"
            


        
         
    def stop(self):
        self.stop_event.set()
        self.thread.join()    


f = Flow()
t = TCP_IP(f._format)
t.start()
tm.sleep(360)
t.stop()
f.stop()
for x in f.end_flow:
    print(x)
print(len(f.flow_storg),len(f.end_flow),f.flow_index)