"""Executable *model*, not broker/SDK. SQLite point-set semantics on disposable DB.
Single branch, one trusted coordinator, sequential operation scheduling. No guest SQL,
network, durable token store, receipt protocol, migration or crash qualification.
"""
import secrets
import sqlite3
from dataclasses import dataclass
from contextlib import contextmanager

@dataclass(frozen=True)
class Snapshot:
    principal: str
    store: str
    incarnation: int
    values: tuple  # (object, version, value)
    deadline: int

class Contract:
    MAX_SET = 16
    MAX_TOKENS = 32
    TTL = 8  # logical fixture ticks, not wall time
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE state(id INTEGER PRIMARY KEY CHECK(id=1), incarnation INTEGER NOT NULL);
        INSERT INTO state VALUES(1,1);
        CREATE TABLE objects(id INTEGER PRIMARY KEY, governed INTEGER NOT NULL);
        CREATE TABLE versions(v INTEGER PRIMARY KEY AUTOINCREMENT, object INTEGER REFERENCES objects(id), value INTEGER NOT NULL);
        CREATE TABLE head(object INTEGER PRIMARY KEY REFERENCES objects(id), version INTEGER REFERENCES versions(v));
        CREATE TABLE grants(principal TEXT,object INTEGER REFERENCES objects(id),rights INTEGER,PRIMARY KEY(principal,object));
        CREATE TABLE classified(object INTEGER PRIMARY KEY REFERENCES objects(id));
        """)
        self.store = secrets.token_hex(16)
        self.tokens = {}
        self.tick = 0

    @contextmanager
    def tx(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        else:
            self.db.execute("COMMIT")

    def add(self, oid, value, governed=False):
        with self.tx():
            self.db.execute("INSERT INTO objects VALUES(?,?)",(oid,int(governed)))
            self._write(oid,value)

    def _write(self, oid, value):
        v=self.db.execute("INSERT INTO versions(object,value) VALUES(?,?)",(oid,value)).lastrowid
        self.db.execute("INSERT OR REPLACE INTO head VALUES(?,?)",(oid,v))

    def grant(self,p,o,rights):
        with self.tx():
            self.db.execute("INSERT OR REPLACE INTO grants VALUES(?,?,?)",(p,o,rights))

    def revoke(self,p,o):
        with self.tx():self.db.execute("DELETE FROM grants WHERE principal=? AND object=?",(p,o))

    def classify(self,o):
        with self.tx():self.db.execute("INSERT INTO classified VALUES(?)",(o,))

    def _allowed(self,p,o,rights):
        return self.db.execute("""SELECT count(*) FROM grants g
            WHERE g.principal=? AND g.object=? AND (g.rights & ?)=?
            AND NOT EXISTS(SELECT 1 FROM classified c WHERE c.object=g.object)""",(p,o,rights,rights)).fetchone()==(1,)

    def _row(self,o):
        return self.db.execute("SELECT h.object,h.version,v.value FROM head h JOIN versions v ON v.v=h.version AND v.object=h.object WHERE h.object=?",(o,)).fetchone()

    def _inc(self):
        return self.db.execute("SELECT incarnation FROM state").fetchone()[0]

    def _advance(self):
        self.tick+=1
        self.tokens={k:v for k,v in self.tokens.items() if v.deadline>=self.tick}

    def snapshot(self,p,objects):
        self._advance()
        if not 0<len(objects)<=self.MAX_SET or len(set(objects))!=len(objects):return ("Rejected",None)
        if len(self.tokens)>=self.MAX_TOKENS:return ("Busy",None)
        with self.tx():
            if not all(self._allowed(p,o,1) for o in objects):return ("Denied",None)
            rows=tuple(self._row(o) for o in objects)
            if None in rows:return ("Denied",None)
            s=Snapshot(p,self.store,self._inc(),rows,self.tick+self.TTL)
        token=secrets.token_hex(32)
        self.tokens[token]=s
        # Public result deliberately excludes global generation and internal version IDs.
        return ("OK",(token,tuple((o,x) for o,_,x in rows)))

    def commit(self,p,token,changes,action=None):
        self._advance()
        s=self.tokens.get(token)
        if s is None or s.principal!=p or s.store!=self.store:return "Denied"
        if not 0<len(changes)<=self.MAX_SET:return "Rejected"
        old={o:(v,x) for o,v,x in s.values}
        if not set(changes)<=set(old):return "Rejected"
        if any(type(x) is not int or not -(2**63)<=x<2**63 for x in changes.values()):return "Rejected"
        with self.tx():
            # Rights and classification precede stale-version disclosure.
            if not all(self._allowed(p,o,3 if o in changes else 1) for o in old):return "Denied"
            governed={o for o in changes if self.db.execute("SELECT governed FROM objects WHERE id=?",(o,)).fetchone()==(1,)}
            if governed:
                # Model of a fixed trusted domain action. No arbitrary callback.
                # All balance dependencies fixed by trusted policy, not the client.
                if action!="transfer-1-2" or set(old)!={1,2} or set(changes)!={1,2} or governed!={1,2}:return "Denied"
                if changes[1]<0 or changes[2]<0 or changes[1]>=old[1][1] or changes[1]+changes[2]!=old[1][1]+old[2][1]:return "Rejected"
            elif action is not None:return "Rejected"
            if s.incarnation!=self._inc():return "Conflict"
            if any(self._row(o)!=(o,v,x) for o,(v,x) in old.items()):return "Conflict"
            for o,x in sorted(changes.items()):
                if x!=old[o][1]:self._write(o,x)
        del self.tokens[token]
        return "Committed"

    def checkout(self, versions):
        # Trusted fixture admin. Data only; no authority or version allocator rollback.
        with self.tx():
            for o,v in versions.items():
                assert self.db.execute("SELECT count(*) FROM versions WHERE v=? AND object=?",(v,o)).fetchone()==(1,)
                self.db.execute("UPDATE head SET version=? WHERE object=?",(v,o))
            self.db.execute("UPDATE state SET incarnation=incarnation+1")
