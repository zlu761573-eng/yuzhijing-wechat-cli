"""Message-scoped cached-image inventory/export, without raw XML/key output."""
import datetime as dt
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from . import cache, contacts, messages, content, image_codec
from .image_config import load_config, source_identity

HEX = re.compile(rb'(?<![0-9a-fA-F])([0-9a-fA-F]{32})(?![0-9a-fA-F])')
NAME = re.compile(r'^([0-9a-f]{32})(?:_[ht])?\.dat$', re.I)


def cache_index(storage, username):
    root=storage.parent/'msg/attach'/hashlib.md5(username.encode()).hexdigest()
    result={}
    for path in root.glob('????-??/Img/*.dat'):
        match=NAME.fullmatch(path.name)
        if not match or path.is_symlink() or not path.is_file():
            continue
        if root.resolve() not in path.resolve().parents:
            raise RuntimeError('image cache escapes selected chat')
        result.setdefault(match[1].lower(),[]).append(path)
    return result


def message_hashes(row):
    import xml.etree.ElementTree as ET
    xml=content.decompress_content(row['message_content'] or '')
    hashes=[]
    try:
        image=ET.fromstring(xml[xml.index('<msg>'):]).find('img')
        value=image.get('md5','') if image is not None else ''
        if re.fullmatch('[0-9a-fA-F]{32}',value):hashes.append(value.lower())
    except (ValueError,ET.ParseError):
        pass
    # Packed info contains local cache identifiers distinct from XML md5.
    # Values never leave the CLI unless they match an actual chat cache file.
    packed=[]
    for field in row.keys():
        if 'packed' not in field.lower():continue
        value=row[field]
        if isinstance(value,str):value=value.encode()
        if isinstance(value,bytes):packed.extend(x.decode().lower() for x in HEX.findall(value))
    return hashes, packed


def run(args, data_dir):
    from .decrypt_pipeline import find_db_storage
    from .snapshot import active
    ctx=contacts.resolve_chat_context(args.target)
    if not ctx:raise RuntimeError('chat not found')
    storage=find_db_storage()
    if storage is None:raise RuntimeError('local account unavailable')
    current=active(data_dir)
    if current and current['source_identity']['id']!=source_identity(storage):
        raise RuntimeError('snapshot and image cache belong to different accounts')
    config=load_config(data_dir,storage)
    index=cache_index(storage,ctx['username'])
    table=messages._msg_table_name(ctx['username'])
    rows=[];locations=[]
    for relative in messages._list_message_dbs():
        conn=cache.get(relative)
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():continue
        locations.append(relative)
        mapping=messages._build_sender_map(relative)
        where=['local_type=3'];params=[]
        for flag,operator in [('since','>='),('until','<')]:
            value=getattr(args,flag,None)
            if value:
                stamp=messages._parse_ts(value)
                if stamp is None:raise RuntimeError('invalid date')
                where.append('create_time '+operator+' ?');params.append(stamp)
        for row in conn.execute(f"SELECT * FROM [{table}] WHERE {' AND '.join(where)} ORDER BY create_time",params):
            sender=mapping.get(row['real_sender_id'],'')
            if args.sender and sender!=args.sender:continue
            hashes,packed=message_hashes(row)
            matched=list(dict.fromkeys(value for value in hashes+packed if value in index))
            candidates=[path for value in matched for path in index[value]]
            # Prefer originals/full-size variants; thumbnail is an explicit fallback.
            candidates.sort(key=lambda p:('_t.dat' in p.name,-p.stat().st_size))
            item={'source_db':relative,'local_id':row['local_id'],'create_time':row['create_time'],
                  'time':dt.datetime.fromtimestamp(row['create_time']).astimezone().isoformat(),
                  'message_md5':hashes[0] if hashes else None,'cache_ids':matched,
                  'available_variants':len(candidates),'status':'cached' if candidates else 'missing-local-cache'}
            rows.append((item,candidates))
    rows.sort(key=lambda pair:(pair[0]['create_time'],pair[0]['source_db'],pair[0]['local_id']))
    selected=rows[:args.limit] if args.limit is not None else rows
    if args.export:
        if not args.output:raise RuntimeError('--export requires --output')
        out=Path(args.output).expanduser().resolve();out.mkdir(parents=True,exist_ok=True)
        for item,candidates in selected:
            if not candidates:continue
            errors=[]
            for path in candidates:
                stem=f"{item['create_time']}_{Path(item['source_db']).stem}_{item['local_id']}_{path.stem}"
                temp=out/(stem+'.tmp')
                try:
                    with path.open('rb') as stream:magic=stream.read(6)
                    if magic==image_codec.V2_MAGIC_6 and not config.get('image_aes_key'):
                        errors.append('image-key-unavailable');continue
                    product,fmt=image_codec.decrypt_dat(path,temp,aes_key=config.get('image_aes_key'),xor_key=config.get('image_xor_key',0x88))
                    if product is None:errors.append('decode-failed');continue
                    # Verify the whole raster, not just a plausible magic header.
                    from PIL import Image
                    with Image.open(product) as im:
                        im.load();width,height=im.size
                    final=out/(stem+'.'+fmt);product.replace(final)
                    item.update(status='exported',path=str(final),width=width,height=height,
                                variant='thumbnail' if path.stem.endswith('_t') else 'full',
                                sha256=hashlib.sha256(final.read_bytes()).hexdigest())
                    break
                except Exception as error:
                    errors.append(type(error).__name__)
                finally:temp.unlink(missing_ok=True)
            else:item.update(status='failed',errors=sorted(set(errors)))
    items=[x[0] for x in selected]
    counts={name:sum(x['status']==name for x in items) for name in ['cached','exported','failed','missing-local-cache']}
    return {'command':'images','chat_name':ctx['display_name'],'message_databases':locations,
            'total_image_messages':len(rows),'selected':len(items),'counts':counts,
            'snapshot_id':current['snapshot_id'] if current else None,
            'upstream_sync_complete':False,'items':items}
