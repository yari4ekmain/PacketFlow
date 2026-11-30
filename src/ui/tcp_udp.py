import flet as ft
import datetime
from core import TCP_IP,get_outbound_local_ip
import asyncio
import queue

class TCP_USP(ft.Container):
    def __init__(self,cache,inform):
        super().__init__()
        self.inf = inform
        self.packet_queue = queue.Queue(maxsize=3000)
        self.capture = TCP_IP(self.callback)
        self._mounted = False
        self.dropped_packets = 0
        self.cache = cache
        self.content = ft.ListView([],scroll=ft.ScrollMode.AUTO)
        self.ip_addres = get_outbound_local_ip()
        self.buttom_bar = ft.Row([
            ft.IconButton(icon=ft.Icons.START, on_click=self._start,bgcolor="#1eac49"),
            ft.TextField(width=100),
            ft.IconButton(icon=ft.Icons.STOP,bgcolor="#790000",on_click=self.will_unmount),
            ft.IconButton(icon=ft.Icons.SETTINGS,bgcolor="#000000")
        ],expand=True,alignment=ft.MainAxisAlignment.SPACE_AROUND)
    def did_mount(self):
        self._mounted = True
        self.page.run_task(self.consume_packets)
        self.page.floating_action_button = ft.FloatingActionButton(
            self.buttom_bar,
            width=300,
            bgcolor="#363636"
        )
        self.page.update()
    def _start(self, e):
        self.capture.start()

    def _stop(self, e):
        self.capture.stop()

    def will_unmount(self):
        self._mounted = False
        self.capture.stop()

    def callback(self, packet):
        try:
            self.packet_queue.put_nowait(packet)
        except queue.Full:
            self.dropped_packets += 1
    def _start(self,e):
        tsp_ip = TCP_IP(self.callback)
        tsp_ip.start()
    async def consume_packets(self):
        while self._mounted:
            batch = []
            for _ in range(100):
                try:
                    batch.append(self.packet_queue.get_nowait())
                except queue.Empty: break
            for packet in batch:
                payload = packet["payload"][:64]
                hex_view = payload.hex(" ")
                ascii_view = "".join(
                    chr(b) if 32 <= b <= 126 else "."
                    for b in payload
                )
                time = ft.Text(str(datetime.datetime.now()),size=10)
                src_is_local = packet["src_ip"] == self.ip_addres
                dst_is_local = packet["dst_ip"] == self.ip_addres

                src = ft.Text(
                    f'{packet["src_ip"]}:{packet["src_port"]}',
                    color="#008f00" if src_is_local else "#b9b9b9"
                )

                dst = ft.Text(
                    f'{packet["dst_ip"]}:{packet["dst_port"]}',
                    color="#008f00" if dst_is_local else "#b9b9b9"
                )
                details = ft.Text(
                    f'Flags: {packet["flags"] or "-"} | '
                    f'Payload: {len(packet["payload"])} bytes'
                )
                if src_is_local:
                    direction = "OUTGOING ↑"
                    direction_color = "#22c55e"

                elif dst_is_local:
                    direction = "INCOMING ↓"
                    direction_color = "#3b82f6"

                else:
                    direction = "OTHER"
                    direction_color = "#b9b9b9"
                card = ft.Container(
                    content=ft.Column([
                        time,
                        ft.Row([
                            ft.Text(packet["protocol"]),
                            src,
                            ft.Text("→"),
                            dst,
                            ft.Text(direction, color=direction_color)
                        ]),
                        details,
                        ft.Text(
                            f"HEX: {hex_view}\nASCII: {ascii_view}"
                        )
                    ]),
                    bgcolor="#313030",
                    border_radius=15,
                    padding=15,
                    margin=5
                )

                self.content.controls.append(card)

            if batch:
                del self.content.controls[:-500]
                self.content.update()

            await asyncio.sleep(0.1)
