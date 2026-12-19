"""ProstoDesk volunteer IPv4 rendezvous node."""
import getpass, hashlib, hmac, http.client, json, os, re, secrets, socket
import struct, sys, threading, time
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, PrivateFormat, NoEncryption

HOME = Path('/var/lib/pdmatch')
PORT = 43781
HOST = 'match.prostodesk.tech'


def identity():
    path = HOME / 'identity'
    if not path.exists():
        key = Ed25519PrivateKey.generate()
        raw = key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
        with path.open('xb') as f:
            f.write(raw)
    return Ed25519PrivateKey.from_private_bytes(path.read_bytes())


def packet(key, code=None, nickname=None):
    pub = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    data = dict(pub=pub, timestamp=int(time.time()), nonce=secrets.token_hex(16), version='0.1.0')
    if code is not None:
        data['code'] = code
        if nickname is not None:
            data['nickname'] = nickname
    data['signature'] = key.sign(json.dumps(data, sort_keys=True).encode()).hex()
    return data


def update(key, code=None, nickname=None):
    conn = http.client.HTTPSConnection(HOST, timeout=12)
    try:
        conn.request('POST', '/v1/activate' if code else '/v1/beat',
                     json.dumps(packet(key, code, nickname)), {'Content-Type':'application/json'})
        response = conn.getresponse()
        if response.status == 428 and code and nickname is None:
            return None
        if response.status != 200:
            raise ValueError('HTTP %d' % response.status)
        mid = json.loads(response.read(512))['mid']
        if not re.fullmatch(r'M-[0-9]{8,}', mid):
            raise ValueError('M-ID')
        return mid
    finally:
        conn.close()


def serve(key, sock, lease):
    secret = secrets.token_bytes(32)
    slots = {}
    second = count = 0
    while True:
        raw, addr = sock.recvfrom(129)
        now = int(time.monotonic())
        if now != second:
            second, count = now, 0
            slots = {k:v for k,v in slots.items() if v[0] > now}
        count += 1
        if count > 1000 or len(raw) != 96:
            continue
        try:
            if raw.startswith(b'PDQ1'):
                sock.sendto(key.sign(raw), addr)
                continue
            if now >= lease[0] or raw[:4] != b'PDM1' or raw[36] > 1:
                continue
            address = socket.inet_aton(addr[0]) + struct.pack('!H',addr[1])
            def cookie(bucket):
                return hmac.digest(secret, address + raw[:37] + struct.pack('!Q',bucket), 'sha256')
            if not any(hmac.compare_digest(raw[37:69],cookie(t)) for t in (now//10,now//10-1)):
                sock.sendto(b'PDC1'+raw[4:37]+cookie(now//10),addr)
                continue
            pair, side = raw[4:36], raw[36]
            if pair not in slots:
                if len(slots) >= 4096:
                    continue
                slots[pair] = (now+30,{})
            peers = slots[pair][1]
            repeat = side in peers
            if peers.setdefault(side,addr) != addr:
                continue
            if len(peers)==2:
                for i,dst in peers.items():
                    if repeat and i != side:
                        continue
                    ip,port = peers[1-i]
                    sock.sendto(b'PDR1'+pair+socket.inet_aton(ip)+struct.pack('!H',port),dst)
        except OSError:
            continue


def main():
    os.umask(0o077)
    existing = (HOME / "identity").exists()
    key = identity()
    if sys.argv[1:] == ['activate']:
        try:
            if existing:
                print('Зареєстровано',update(key))
                return
        except Exception:
            pass
        code = getpass.getpass('Одноразовий код активації (16 цифр) ')
        if not re.fullmatch('[0-9]{16}',code):
            sys.exit('Потрібно 16 цифр')
        try:
            mid = update(key,code)
            if mid is None:
                nick = input('Груповий код. Введіть ім’я або нік волонтера ').strip()
                if not 1 <= len(nick) <= 80 or not nick.isprintable():
                    sys.exit('Потрібно від 1 до 80 видимих символів')
                mid = update(key,code,nick)
            print('Активовано',mid)
        except Exception as exc:
            sys.exit('Помилка активації — '+str(exc))
        return
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind(('',PORT))
        lease = [0]
        thread = threading.Thread(target=serve,args=(key,sock,lease),daemon=True)
        thread.start()
        last = None
        while thread.is_alive():
            try:
                mid = update(key)
                if mid != last:
                    print('Підключено',mid,flush=True)
                lease[0] = time.monotonic()+180
                last = mid
            except Exception as exc:
                if last is not False:
                    print('Помилка зв’язку',type(exc).__name__,flush=True)
                last = False
            time.sleep(60)
        sys.exit(1)


if __name__ == '__main__':
    main()
