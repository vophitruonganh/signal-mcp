import json, os, socket, threading

ME = "me-uuid"
os.environ.setdefault("SIGNAL_CHECKER", "off")  # tests never ask a real model


class FakeDaemon:
    """Fake signal-cli JSON-RPC daemon on a unix socket."""

    def __init__(self, path):
        self.calls, self.clients = [], []
        self.srv = socket.socket(socket.AF_UNIX)
        self.srv.bind(path)
        self.srv.listen()
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            self.clients.append(c)
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()

    def _serve(self, c):
        try:
            for line in c.makefile("r", encoding="utf-8"):
                req = json.loads(line)
                self.calls.append((req["method"], req.get("params")))
                result = {
                    "listGroups": [
                        {"id": "G1=", "name": "Dev", "isMember": True, "members": [
                            {"uuid": u, "number": f"+8490000000{i}", "isAdmin": u == ME}
                            for i, u in enumerate((ME, "u2", "u3", "u4", "u5"))]},
                        {"id": "G2=", "name": "Fun", "isMember": True},
                        {"id": "G3=", "name": "Old", "isMember": False},
                    ],
                    "getUserStatus": [{"uuid": ME}],
                    "listContacts": [
                        {"uuid": u, "number": f"+8490000000{i}", "name": "",
                         "profile": {"givenName": given, "familyName": family}}
                        for i, (u, given, family) in enumerate((
                            (ME, "Sam", "Lee"), ("u2", "Lan", "Tran"), ("u3", "Zo\u00eb (QA)", None),
                            ("u4", "Lan", "Pham"), ("u5", None, None)))],
                }.get(req["method"], {"timestamp": 1})
                c.sendall((json.dumps({"jsonrpc": "2.0", "id": req["id"], "result": result}) + "\n").encode())
        except OSError:
            pass

    def push(self, envelope):
        line = (json.dumps({"jsonrpc": "2.0", "method": "receive", "params": {"envelope": envelope}}) + "\n").encode()
        for c in list(self.clients):
            try:
                c.sendall(line)
            except OSError:
                pass

    def close(self):
        self.srv.close()


def envelope(group="G1=", text="hi", tag=True, ts=100, sender="u2", reply=False):
    data = {"message": text, "timestamp": ts}
    if group:
        data["groupInfo"] = {"groupId": group}
    if tag:
        data["mentions"] = [{"uuid": ME}]
    if reply:
        data["quote"] = {"authorUuid": ME}
    return {"sourceUuid": sender, "sourceName": "Ann", "timestamp": ts, "dataMessage": data}
