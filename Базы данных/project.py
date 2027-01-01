# -*- coding: utf-8 -*-
"""
js_db.py — учебный проект: in-memory «база данных» на чистом Python,
спроектированная так, как устроены простые JS-базы (например, LokiJS,
lowdb, NeDB): данные живут в памяти, сохраняются одним JSON-файлом,
запросы — по полям, индексы — словари, курсор — цепочка методов.
Один файл, только стандартная библиотека. Запуск: python js_db.py

Никакого SQL, никаких sqlite3/psycopg — только dict/list/json,
как в JS-мире. Всё по-русски в комментариях и отчётах.
"""

import os
import sys
import json
import datetime
import re
import time
import csv
import io
import math
import random
import hashlib
import base64
import zlib
import copy

random.seed(42)

CONFIG = {
    "data_file": "jsdb_data.json",         
    "backup_file": "jsdb_data.backup.json",
    "report_file": "jsdb_report.txt",
    "json_report_file": "jsdb_report.json",
    "csv_report_file": "jsdb_report.csv",
    "log_file": "jsdb_log.jsonl",
    "seed_count": 60,                
    "max_export_rows": 500,
    "page_size_default": 10,
    "query_limit_default": 1000,
    "index_cache_ttl_seconds": 5.0,
    "slow_query_ms": 5.0,
    "backup_count_keep": 5,
}

def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def now_iso():
    return datetime.datetime.now().isoformat(timespec="seconds")

def safe_str(value):
    try:
        return str(value)
    except Exception:
        return "<не удалось>"

def clamp(value, lo, hi):
    return max(lo, min(hi, value))

def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)

def uid():
    t = int(time.time() * 1000) & 0xFFFFFFFF
    return base64.b32encode(t.to_bytes(4, "big")).decode("ascii").rstrip("=").lower()

def millis():
    return time.time() * 1000.0


class Store:

    def __init__(self, path, backup_path):
        self.path = path
        self.backup_path = backup_path
        self.collections = {}        
        self.meta = {"created_at": now_iso(), "engine": "js_db учебный"}
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    doc = json.load(f)
                if isinstance(doc, dict) and isinstance(doc.get("collections"), dict):
                    self.collections = {k: list(v) for k, v in doc["collections"].items()}
                    if isinstance(doc.get("meta"), dict):
                        self.meta.update(doc["meta"])
                    return
            except (OSError, json.JSONDecodeError):
                pass
       
        self.collections = {}

    def save(self):
        """Один атомарный проход: сначала резервная копия, потом основной файл."""
        self._rotate_backups()
        doc = {"meta": self.meta, "collections": self.collections}
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path) 
            return True
        except OSError:
            return False

    def _rotate_backups(self):
        if not os.path.exists(self.path):
            return
        try:
            if os.path.exists(self.backup_path):
                os.replace(self.backup_path, self.backup_path + ".1")
            os.replace(self.path, self.backup_path)
        except OSError:
            pass

    def collection(self, name):
        if name not in self.collections:
            self.collections[name] = []
        return self.collections[name]

    def drop_collection(self, name):
        if name in self.collections:
            del self.collections[name]
            return True
        return False

    def list_collections(self):
        return sorted(self.collections.keys())

    def count_all(self):
        return {name: len(rows) for name, rows in self.collections.items()}

def make_doc(fields, _id=None):
    doc = {"_id": _id if _id else uid(), "created_at": now_iso(), "updated_at": now_iso()}
    doc.update(fields)
    return doc

def touch_doc(doc):
    doc["updated_at"] = now_iso()
    return doc

class Cursor:
    def __init__(self, rows):
        self._rows = list(rows)
        self._limit = CONFIG["query_limit_default"]
        self._skip = 0
        self._sort_key = None
        self._sort_reverse = False
        self._project_fields = None
        self._count_only = False

    def where(self, cond):
        if cond is None:
            return self
        if callable(cond):
            self._rows = [r for r in self._rows if cond(r)]
        elif isinstance(cond, dict):
            self._rows = [r for r in self._rows if self._match_dict(r, cond)]
        return self

    def _match_dict(self, doc, cond):
        for k, v in cond.items():
            if k not in doc:
                return False
            if isinstance(v, dict) and "$gt" in v:
                if not is_number(doc[k]) or not is_number(v["$gt"]):
                    return False
                if not (doc[k] > v["$gt"]):
                    return False
            elif isinstance(v, dict) and "$lt" in v:
                if not is_number(doc[k]) or not is_number(v["$lt"]):
                    return False
                if not (doc[k] < v["$lt"]):
                    return False
            elif isinstance(v, dict) and "$in" in v:
                if doc[k] not in v["$in"]:
                    return False
            elif isinstance(v, dict) and "$regex" in v:
                try:
                    if not re.search(v["$regex"], safe_str(doc[k])):
                        return False
                except re.error:
                    return False
            else:
                if doc[k] != v:
                    return False
        return True

    def eq(self, field, value):
        self._rows = [r for r in self._rows if r.get(field) == value]
        return self

    def gt(self, field, value):
        self._rows = [r for r in self._rows if is_number(r.get(field)) and r[field] > value]
        return self

    def lt(self, field, value):
        self._rows = [r for r in self._rows if is_number(r.get(field)) and r[field] < value]
        return self

    def in_(self, field, values):
        self._rows = [r for r in self._rows if r.get(field) in values]
        return self

    def regex(self, field, pattern):
        try:
            rx = re.compile(pattern)
        except re.error:
            self._rows = []
            return self
        self._rows = [r for r in self._rows if rx.search(safe_str(r.get(field)))]
        return self

    def search_text(self, text):
      
        words = [w.lower() for w in re.split(r"\s+", text.strip()) if w]
        if not words:
            return self
        def matches(doc):
            hay = " ".join(safe_str(v) for v in doc.values()).lower()
            return all(w in hay for w in words)
        self._rows = [r for r in self._rows if matches(r)]
        return self

    def sort(self, field, reverse=False):
        self._sort_key = field
        self._sort_reverse = reverse
        return self

    def skip(self, n):
        self._skip = clamp(int(n), 0, 10**6)
        return self

    def limit(self, n):
        self._limit = clamp(int(n), 0, CONFIG["query_limit_default"])
        return self

    def project(self, fields):
        self._project_fields = list(fields)
        return self

    def count(self):
        self._count_only = True
        return len(self._apply())

    def first(self):
        rows = self._apply()
        return rows[0] if rows else None

    def to_list(self):
        return self._apply()

    def _apply(self):
        rows = list(self._rows)
        if self._sort_key is not None:
            rows.sort(key=lambda r: (r.get(self._sort_key) is None, r.get(self._sort_key)), reverse=self._sort_reverse)
        if self._skip:
            rows = rows[self._skip:]
        if self._limit:
            rows = rows[:self._limit]
        if self._project_fields is not None:
            rows = [{k: r.get(k) for k in self._project_fields} for r in rows]
        return rows

class Index:

    def __init__(self, field, ttl_seconds=None):
        self.field = field
        self.ttl = ttl_seconds if ttl_seconds is not None else CONFIG["index_cache_ttl_seconds"]
        self.map = {}
        self.built_at = 0.0

    def build(self, rows):
        self.map = {}
        for i, r in enumerate(rows):
            v = r.get(self.field)
            key = self._norm(v)
            self.map.setdefault(key, []).append(i)
        self.built_at = millis()
        return self

    def _norm(self, value):
        if isinstance(value, str):
            return value.lower()
        if isinstance(value, bool):
            return str(value)
        if value is None:
            return "__null__"
        return value

    def valid(self, rows):
        if not self.map:
            return False
        return (millis() - self.built_at) < self.ttl * 1000.0

    def lookup(self, rows, value):
        if not self.valid(rows):
            self.build(rows)
        key = self._norm(value)
        idxs = self.map.get(key, [])
        return [rows[i] for i in idxs if i < len(rows)]

    def lookup_range(self, rows, lo, hi):
        if not self.valid(rows):
            self.build(rows)
        out = []
        for key, idxs in self.map.items():
            if is_number(key) and is_number(lo) and is_number(hi) and lo <= key <= hi:
                for i in idxs:
                    if i < len(rows):
                        out.append(rows[i])
        return out

class Collection:
    def __init__(self, store, name):
        self.store = store
        self.name = name
        self.indexes = {}     

    def _rows(self):
        return self.store.collection(self.name)

    def insert(self, doc):
        doc = make_doc(doc)
        self._rows().append(doc)
        return doc

    def insert_many(self, docs):
        return [self.insert(d) for d in docs]

    def find(self, cond=None):
        return Cursor(self._rows()).where(cond)

    def find_one(self, cond=None):
        return Cursor(self._rows()).where(cond).first()

    def update(self, cond, new_fields):
        count = 0
        for doc in self._rows():
            if self._match(doc, cond):
                doc.update(new_fields)
                touch_doc(doc)
                count += 1
        return count

    def _match(self, doc, cond):
        if cond is None:
            return True
        if callable(cond):
            return cond(doc)
        if isinstance(cond, dict):
            return Cursor._match_dict(Cursor, doc, cond) if False else self._match_dict_static(doc, cond)
        return False

    @staticmethod
    def _match_dict_static(doc, cond):
        for k, v in cond.items():
            if k not in doc:
                return False
            if isinstance(v, dict) and "$gt" in v:
                if not is_number(doc[k]) or not (doc[k] > v["$gt"]):
                    return False
            elif isinstance(v, dict) and "$lt" in v:
                if not is_number(doc[k]) or not (doc[k] < v["$lt"]):
                    return False
            elif isinstance(v, dict) and "$in" in v:
                if doc[k] not in v["$in"]:
                    return False
            elif isinstance(v, dict) and "$regex" in v:
                try:
                    if not re.search(v["$regex"], safe_str(doc[k])):
                        return False
                except re.error:
                    return False
            else:
                if doc[k] != v:
                    return False
        return True

    def remove(self, cond):
        before = len(self._rows())
        self._rows()[:] = [d for d in self._rows() if not self._match(d, cond)]
        return before - len(self._rows())

    def ensure_index(self, field):
        if field not in self.indexes:
            self.indexes[field] = Index(field).build(self._rows())
        return self.indexes[field]

    def find_by_index(self, field, value):
        idx = self.ensure_index(field)
        return idx.lookup(self._rows(), value)

    def count(self, cond=None):
        if cond is None:
            return len(self._rows())
        return len(Cursor(self._rows()).where(cond).to_list())

    def distinct(self, field):
        seen = set()
        out = []
        for r in self._rows():
            v = r.get(field)
            if v not in seen:
                seen.add(v)
                out.append(v)
        return out

    def stats(self):
        rows = self._rows()
        sizes = [len(safe_str(r)) for r in rows]
        return {
            "name": self.name,
            "count": len(rows),
            "avg_doc_chars": round(sum(sizes) / max(1, len(sizes)), 1),
            "max_doc_chars": max(sizes) if sizes else 0,
            "indexes": list(self.indexes.keys()),
        }

class Transaction:

    def __init__(self, store):
        self.store = store
        self.snapshot = copy.deepcopy(store.collections)
        self.committed = False
        self.rolled_back = False

    def commit(self):
        self.committed = True
        return True

    def rollback(self):
        if not self.committed:
            self.store.collections = self.snapshot
        self.rolled_back = True
        return True


class Log:
    def __init__(self, path):
        self.path = path
        self.lines = 0

    def append(self, event, detail=None):
        line = {"ts": now_iso(), "event": event, "detail": safe_str(detail) if detail else None}
        try:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
            self.lines += 1
        except OSError:
            pass
        return line

    def tail(self, n=20):
        out = []
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            for line in lines[-n:]:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    out.append({"raw": line.strip()})
        except OSError:
            pass
        return out


def aggregate(rows, field, op="count"):
    vals = [r.get(field) for r in rows if is_number(r.get(field))]
    if op == "count":
        return len(vals)
    if not vals:
        return None
    if op == "sum":
        return sum(vals)
    if op == "avg":
        return round(sum(vals) / len(vals), 2)
    if op == "min":
        return min(vals)
    if op == "max":
        return max(vals)
    return None

def group_by(rows, key_field, agg_field=None, op="count"):
    groups = {}
    for r in rows:
        k = r.get(key_field)
        groups.setdefault(k, []).append(r)
    out = {}
    for k, g in groups.items():
        if agg_field is None:
            out[k] = len(g)
        else:
            out[k] = aggregate(g, agg_field, op)
    return out

def join(left, right, left_key, right_key, how="inner"):
    right_map = {}
    for r in right:
        right_map.setdefault(r.get(right_key), []).append(r)
    out = []
    for l in left:
        lk = l.get(left_key)
        matches = right_map.get(lk)
        if matches:
            for m in matches:
                merged = copy.copy(l)
                merged.update({("r_" + k): v for k, v in m.items()})
                out.append(merged)
        elif how in ("left", "outer"):
            merged = copy.copy(l)
            out.append(merged)
    if how in ("right", "outer"):
        left_keys = set(l.get(left_key) for l in left)
        for r in right:
            if r.get(right_key) not in left_keys:
                merged = copy.copy(r)
                out.append(merged)
    return out

def export_json(store, path):
    doc = {"meta": store.meta, "collections": store.collections, "exported_at": now_iso()}
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False

def export_json_lines(store, path):
    try:
        with open(path, "w", encoding="utf-8") as f:
            for name, rows in store.collections.items():
                for r in rows:
                    line = {"_collection": name, **r}
                    f.write(json.dumps(line, ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False

def export_csv(store, path, collection_name, max_rows=None):
    rows = store.collection(collection_name)
    if max_rows is not None:
        rows = rows[:max_rows]
    if not rows:
        return False
    fields = []
    for r in rows:
        for k in r.keys():
            if k not in fields:
                fields.append(k)
    try:
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(fields)
            for r in rows:
                w.writerow([safe_str(r.get(k)) for k in fields])
        return True
    except OSError:
        return False

def import_json(store, path, collection_name):

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return 0
    if isinstance(data, dict) and isinstance(data.get("collections"), dict):

        rows = data["collections"].get(collection_name, [])
    elif isinstance(data, list):
        rows = data
    else:
        rows = []
    existing_ids = set(r.get("_id") for r in store.collection(collection_name))
    count = 0
    for r in rows:
        if isinstance(r, dict) and r.get("_id") not in existing_ids:
            store.collection(collection_name).append(r)
            count += 1
    return count

def seed(store):
    users = Collection(store, "users")
    products = Collection(store, "products")
    orders = Collection(store, "orders")

    first_names = ["Анна", "Борис", "Вера", "Глеб", "Дина", "Егор", "Жанна", "Захар"]
    last_names = ["Иванова", "Петров", "Сидорова", "Козлов", "Новикова", "Морозов"]
    cities = ["Москва", "Санкт-Петербург", "Казань", "Екатеринбург", "Новосибирск"]
    product_names = ["Кофе в зёрнах 1 кг", "Чай чёрный 200 г", "Мёд липовый 500 мл",
                     "Шоколад 70% 200 г", "Ореховая смесь 300 г", "Каркаде 100 г"]

    for i in range(CONFIG["seed_count"]):
        users.insert({
            "name": random.choice(first_names) + " " + random.choice(last_names),
            "city": random.choice(cities),
            "age": random.randint(18, 68),
            "balance": round(random.uniform(100, 5000), 2),
            "active": random.random() < 0.85,
        })

    for i in range(CONFIG["seed_count"]):
        products.insert({
            "title": random.choice(product_names),
            "price": round(random.uniform(90, 1200), 2),
            "stock": random.randint(0, 99),
            "category": random.choice(["напитки", "сладкое", "снэки"]),
        })

    for i in range(CONFIG["seed_count"]):
        user = random.choice(users._rows())
        product = random.choice(products._rows())
        orders.insert({
            "user_id": user["_id"],
            "product_id": product["_id"],
            "qty": random.randint(1, 5),
            "paid": random.random() < 0.9,
            "created_at": now_iso(),
        })

    return users, products, orders


def report_header(store):
    lines = []
    lines.append("=" * 72)
    lines.append("  JS-БАЗА ДАННЫХ НА ЧИСТОМ PYTHON — УЧЕБНЫЙ ПРОЕКТ (один файл, stdlib)")
    lines.append("  Идея: как lowdb / NeDB / LokiJS — JSON-файл, запросы цепочкой, индексы словарями")
    lines.append("=" * 72)
    lines.append("Начало: " + now_str())
    lines.append("")
    lines.append("-- Хранилище --")
    lines.append("  файл данных: " + CONFIG["data_file"])
    lines.append("  коллекции: " + ", ".join(store.list_collections()) if store.list_collections() else "пусто")
    lines.append("  записей всего: " + str(sum(store.count_all().values())))
    lines.append("")
    return lines

def report_collections_stats(store):
    lines = ["-- Коллекции (статистика) --"]
    for name in store.list_collections():
        col = Collection(store, name)
        s = col.stats()
        lines.append("  " + name + ": " + str(s["count"]) + " док., ср. " + str(s["avg_doc_chars"]) + " симв., индексы: " + ", ".join(s["indexes"]) if s["indexes"] else "  " + name + ": " + str(s["count"]) + " док., индексов нет")
    lines.append("")
    return lines

def report_sample_queries(store):
    users = Collection(store, "users")
    products = Collection(store, "products")
    orders = Collection(store, "orders")
    lines = ["-- Примеры запросов (как в JS: find().where().sort().limit()) --"]

    r = users.find({"city": "Казань"}).sort("name").limit(3).to_list()
    lines.append("  1) users.find({city:'Казань'}).sort('name').limit(3) -> " + str(len(r)) + " записей")

    r = users.find().gt("age", 30).lt("age", 45).count()
    lines.append("  2) users.find().gt('age',30).lt('age',45).count() -> " + str(r))

    r = users.find().regex("name", r"^А").to_list()
    lines.append("  3) users.find().regex('name','^А') -> " + str(len(r)) + " имён на «А»")

    r = products.find().search_text("шоколад").to_list()
    lines.append("  4) products.find().search_text('шоколад') -> " + str(len(r)))

    t0 = millis()
    idx_hits = users.find_by_index("city", "Москва")
    t1 = millis()
    lines.append("  5) find_by_index('city','Москва') -> " + str(len(idx_hits)) + " за " + str(round(t1 - t0, 2)) + " мс")

    avg_bal = aggregate(users._rows(), "balance", "avg")
    lines.append("  6) aggregate(users,'balance','avg') -> " + str(avg_bal))

    gb = group_by(users._rows(), "city", "balance", "sum")
    lines.append("  7) group_by(users,'city','balance','sum') -> " + str({k: round(v, 1) for k, v in gb.items()}))

    joined = join(orders._rows(), users._rows(), "user_id", "_id", how="inner")
    lines.append("  8) join(orders,users,'user_id','_id') -> " + str(len(joined)) + " строк")

    lines.append("  9) distinct(users,'city') -> " + str(users.distinct("city")))

    page = users.find().sort("name").skip(0).limit(5).to_list()
    lines.append("  10) page 1 (skip 0, limit 5) -> " + str(len(page)) + " записей")

    lines.append("")
    return lines

def report_integrity(store, log):
    lines = ["-- Целостность и журнал --"]

    dups = 0
    for name in store.list_collections():
        seen = set()
        for r in store.collection(name):
            if r.get("_id") in seen:
                dups += 1
            seen.add(r.get("_id"))
    lines.append("  дубликатов _id: " + str(dups))

    try:
        with open(CONFIG["data_file"], "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()[:16]
        lines.append("  sha256(файла данных)[:16]: " + digest)
    except OSError:
        lines.append("  файл данных не прочитан")

    tail = log.tail(5)
    lines.append("  последние записи журнала: " + str(len(tail)))
    for line in tail[-3:]:
        lines.append("     " + line.get("ts", "?") + " " + line.get("event", "?") + " " + safe_str(line.get("detail")))
    lines.append("")
    return lines

def report_demo_math():
    """Учебная демонстрация: почему JSON-база — не SQL (и когда ломается)."""
    lines = ["-- Почему это не SQL (учебная арифметика) --"]

    n = 10000
    t0 = millis()
    for _ in range(200):
        [i for i in range(n) if i == 7777]
    t1 = millis()
    t2 = millis()
    d = {i: i for i in range(n)}
    for _ in range(200):
        d.get(7777)
    t3 = millis()
    lines.append("  линейный поиск 200× по 10000: " + str(round(t1 - t0, 2)) + " мс vs словарь(индекс): " + str(round(t3 - t2, 2)) + " мс")

    lines.append("  правило: такая база держит ВСЕ записи в памяти — 100 тыс. строк по 1 КБ ≈ 100 МБ RAM")

    lines.append("  нет типов: 123 и '123' — два разных ключа индекса (в SQL — один тип колонки)")
    lines.append("")
    return lines

def build_text_report(store, log):
    lines = []
    lines += report_header(store)
    lines += report_collections_stats(store)
    lines += report_sample_queries(store)
    lines += report_integrity(store, log)
    lines += report_demo_math()
    lines.append("=" * 72)
    lines.append("  Конец отчёта. Ничего в системе не изменено.")
    lines.append("=" * 72)
    return "\n".join(lines)

def build_json_report(store, log):
    users = Collection(store, "users")
    doc = {
        "meta": {"generated_at": now_iso(), "project": "js_db учебный"},
        "collections": store.count_all(),
        "stats": {name: Collection(store, name).stats() for name in store.list_collections()},
        "sample_queries": {
            "users_in_kazan": users.find({"city": "Казань"}).count(),
            "age_30_45": users.find().gt("age", 30).lt("age", 45).count(),
            "names_start_a": users.find().regex("name", r"^А").count(),
            "avg_balance": aggregate(users._rows(), "balance", "avg"),
            "cities": users.distinct("city"),
        },
        "log_tail": log.tail(5),
    }
    return json.dumps(doc, ensure_ascii=False, indent=2)

def build_csv_report(store):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["collection", "op", "field", "value", "count", "ms"])
    users = Collection(store, "users")
    t0 = millis(); c = users.find({"city": "Казань"}).count(); t1 = millis()
    w.writerow(["users", "eq", "city", "Казань", c, round(t1 - t0, 2)])
    t0 = millis(); c = users.find().gt("age", 30).lt("age", 45).count(); t1 = millis()
    w.writerow(["users", "range", "age", "30..45", c, round(t1 - t0, 2)])
    t0 = millis(); c = users.find_by_index("city", "Москва"); t1 = millis()
    w.writerow(["users", "index", "city", "Москва", len(c), round(t1 - t0, 2)])
    return buf.getvalue()

def main():
    t0 = time.time()
    print("[1/8] Создаю хранилище (один JSON-файл, как lowdb)...")
    store = Store(CONFIG["data_file"], CONFIG["backup_file"])
    log = Log(CONFIG["log_file"])
    log.append("startup", "collections=" + str(store.list_collections()))

    print("[2/8] Генерирую демо-данные (интернет-магазин, " + str(CONFIG["seed_count"]) + " на коллекцию)...")
    users, products, orders = seed(store)
    log.append("seed", "users=" + str(len(users._rows())) + " products=" + str(len(products._rows())) + " orders=" + str(len(orders._rows())))

    print("[3/8] Строю индексы (словарь значение->позиции, TTL-кэш)...")
    users.ensure_index("city")
    users.ensure_index("age")
    products.ensure_index("category")
    orders.ensure_index("user_id")
    log.append("index", "city, age, category, user_id")

    print("[4/8] Транзакция: вставка + откат (учебная)...")
    tx = Transaction(store)
    users.insert({"name": "Тест Транзакция", "city": "Москва", "age": 99, "balance": 0, "active": False})
    tx.rollback()    
    after_rollback = users.find({"name": "Тест Транзакция"}).count()
    log.append("transaction", "rollback, leftover=" + str(after_rollback))

    print("[5/8] Запускаю выборки и агрегатные запросы...")

    p1 = products.find({"category": "напитки"}).gt("price", 200).sort("price").limit(5).to_list()
    top_city = group_by(users._rows(), "city", "balance", "avg")
    log.append("query", "drinks>200=" + str(len(p1)) + " top_city=" + str({k: round(v, 1) for k, v in top_city.items()}))

    print("[6/8] Пишу отчёты...")
    text_report = build_text_report(store, log)
    try:
        with open(CONFIG["report_file"], "w", encoding="utf-8") as f:
            f.write(text_report)
    except OSError as e:
        print("  не удалось записать текстовый отчёт:", safe_str(e))

    try:
        with open(CONFIG["json_report_file"], "w", encoding="utf-8") as f:
            f.write(build_json_report(store, log))
    except OSError as e:
        print("  не удалось записать JSON:", safe_str(e))

    try:
        with open(CONFIG["csv_report_file"], "w", encoding="utf-8", newline="") as f:
            f.write(build_csv_report(store))
    except OSError as e:
        print("  не удалось записать CSV:", safe_str(e))

    print("[7/8] Экспорт/импорт (JSON, JSONL, CSV) и резервная копия...")
    export_json(store, "jsdb_export.json")
    export_json_lines(store, "jsdb_export.jsonl")
    export_csv(store, "jsdb_users.csv", "users", max_rows=CONFIG["max_export_rows"])
    store.save()     # основной файл + ротация бэкапов
    log.append("export", "json, jsonl, csv, backup")

    print("[8/8] Считаю учебную демонстрацию «почему это не SQL»...")
    # (внутри report_demo_math — уже в текстовом отчёте)

    print("")
    print("Готово. Отчёты: " + CONFIG["report_file"] + ", " + CONFIG["json_report_file"] + ", " + CONFIG["csv_report_file"])
    print("Файлы данных: " + CONFIG["data_file"] + " (+ .backup.json), jsdb_export.json, jsdb_export.jsonl, jsdb_users.csv")
    print("Журнал: " + CONFIG["log_file"])
    print("Время:", round(time.time() - t0, 2), "с")
    print("")
    print("Идея:")
    print("  1) Store  — один JSON-файл, загрузка в память, атомарное сохранение с ротацией бэкапов")
    print("  2) Cursor — цепочка find().where({поле:значение}).gt().lt().regex().search_text().sort().skip().limit().project()")
    print("  3) Index  — словарь значение->[позиции] с TTL-кэшем (как LokiJS)")
    print("  4) Transaction — снимок + rollback (не ACID, учебная модель)")
    print("  5) Log    — append-only JSONL (как write-ahead log у NeDB)")
    print("  6) aggregate / group_by / join — учебные, без SQL-синтаксиса")
    print("  7) Экспорт  — JSON (весь), JSONL (построчно), CSV (одна коллекция)")

if __name__ == "__main__":
    main()