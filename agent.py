"""ProstoDesk volunteer IPv4 rendezvous node."""
import getpass, hashlib, hmac, asyncio, ssl, json, os, re, secrets, socket
import struct, sys, threading, time
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, PrivateFormat, NoEncryption

HOME = Path('/var/lib/pdmatch')
PORT = 43781
# Public bootstrap from Classic BuiltinPublicBootstrap.cs.
ENDPOINT = 'wss://91.197.70.98:8445/ws'
PIN = '3e2c28741cadb26c23781d4dd9e200e91b5c4993f71756bcb1eb0754f6cd5ca7'
from websockets.legacy.client import connect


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
    data = dict(pub=pub, timestamp=int(time.time()), nonce=secrets.token_hex(16), version='0.1.1')
    if code is not None:
        data['code'] = code
        if nickname is not None:
            data['nickname'] = nickname
    data['signature'] = key.sign(json.dumps(data, sort_keys=True).encode()).hex()
    return data


ERRORS = {
    'blocked':'Вузол або групу заблоковано',
    'closed':'Група не приймає нових учасників',
    'quota':'Група заповнена',
    'invalid_code':'Код недійсний, закритий або вичерпаний',
    'already_enrolled_ip':'З цієї IPv4 вже додали публічний вузол за останню добу',
    'udp_unreachable':'Перевірте вхідний UDP 43781 і повторіть активацію',
    'public_ipv4_required':'Потрібна публічна IPv4',
    'registered':'Ключ уже зареєстрований',
    'retry':'Повторіть спробу пізніше',
    'unavailable':'Немає зв’язку з центром реєстрації',
}


class Denied(Exception):
    def __init__(self,reason):
        self.reason=reason
        super().__init__(ERRORS.get(reason,'Реєстрацію не підтверджено'))


async def exchange(data):
    context=ssl.create_default_context()
    if PIN:
        # Self-signed Classic bootstrap. Check the exact leaf before sending data.
        context.check_hostname=False
        context.verify_mode=ssl.CERT_NONE
    async with connect(ENDPOINT,ssl=context,family=socket.AF_INET,open_timeout=8,
                       close_timeout=2,max_size=2048,compression=None) as ws:
        cert=ws.transport.get_extra_info('ssl_object').getpeercert(binary_form=True)
        if PIN and not hmac.compare_digest(hashlib.sha256(cert).hexdigest(),PIN):
            raise ssl.SSLError('Сертифікат Global змінився')
        await ws.send(json.dumps(dict(type='hello',volunteerProtocol=1,packet=data)))
        result=json.loads(await ws.recv())
        if result.get('type')!='volunteer':
            raise Denied('unavailable')
        if 'error' in result:
            raise Denied(result['error'])
        if not re.fullmatch(r'M-[0-9]{8,}',result.get('mid','')):
            raise ValueError('M-ID')
        return result


def update(key,code=None,nickname=None):
    return asyncio.run(asyncio.wait_for(exchange(packet(key,code,nickname)),timeout=25))


def serve(key, sock, lease):
    secret = secrets.token_bytes(32)
    slots = {}
    second = count = 0
    while True:
        try:
            raw, addr = sock.recvfrom(129)
        except OSError:
            return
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
            if time.monotonic() >= lease[0] or raw[:4] != b'PDM1' or raw[36] > 1:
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


def remember(result):
    path=HOME/'mid'
    if path.exists() and path.read_text().strip()!=result['mid']:
        raise ValueError('M-ID не збігається зі збереженим')
    if not path.exists():
        tmp=HOME/'mid.new'
        tmp.write_text(result['mid'])
        tmp.replace(path)


def enroll(key,existing):
    if existing:
        try:
            result=update(key)
            remember(result)
            print('Зареєстровано',result['mid'])
            return
        except Denied as error:
            if error.reason!='unregistered':
                raise
    code=getpass.getpass('Код активації (16 цифр) ').strip()
    if not re.fullmatch('[0-9]{16}',code):
        raise ValueError('Потрібно 16 цифр')
    try:
        result=update(key,code)
    except Denied as error:
        if error.reason!='nickname_required':
            raise
        nick=input('Введіть ім’я або нік волонтера ').strip()
        if not 1<=len(nick)<=80 or not nick.isprintable():
            raise ValueError('Потрібно від 1 до 80 видимих символів')
        result=update(key,code,nick)
    remember(result)
    print('Очікує підтвердження' if result.get('pending') else 'Активовано',result['mid'])


def refresh(key,lease):
    started=time.monotonic()
    try:
        result=update(key)
        remember(result)
        if result.get('pending'):
            lease[0]=0
            return 'Очікує підтвердження '+result['mid']
        if result.get('udp') is not True or result.get('lease')!=180:
            lease[0]=0
            return ERRORS['udp_unreachable']
        lease[0]=started+180
        return 'Підключено '+result['mid']
    except Denied as exc:
        if exc.reason not in ('retry','unavailable'):
            lease[0]=0
        return str(exc)
    except Exception as exc:
        return ERRORS['unavailable']+' ('+type(exc).__name__+')'


def main():
    os.umask(0o077)
    existing=(HOME/'identity').exists()
    if not existing and ((HOME/'mid').exists() or sys.argv[1:]!=['activate']):
        sys.exit('Немає ключа identity. Відновіть його з резервної копії')
    key=identity()
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind(('',PORT))
        lease=[0]
        thread=threading.Thread(target=serve,args=(key,sock,lease),daemon=True)
        thread.start()
        if sys.argv[1:]==['activate']:
            try:
                enroll(key,existing)
            except Exception as exc:
                sys.exit('Помилка активації — '+str(exc))
            return
        last=None
        while thread.is_alive():
            status=refresh(key,lease)
            if status!=last:
                print(status,flush=True)
                last=status
            time.sleep(60)
        sys.exit(1)


if __name__=='__main__':
    main()
