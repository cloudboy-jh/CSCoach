/* IndexedDB keeps large evidence packets out of quota-limited Web Storage. */
(function(root) {
  let database, pending = Promise.resolve();
  function open() {
    if (!database) database = new Promise((resolve, reject) => {
      const request = indexedDB.open('cs2-narrative-reader', 1);
      request.onupgradeneeded = () => request.result.createObjectStore('sessions');
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    return database;
  }
  root.ReaderSession = {
    async read() {
      const db = await open();
      return new Promise((resolve, reject) => {
        const request = db.transaction('sessions').objectStore('sessions').get('current');
        request.onsuccess = () => {
          const value=request.result;
          const position=db.transaction('sessions').objectStore('sessions').get('position');
          position.onsuccess=()=>resolve(value ? {...value,storyScroll:position.result ?? value.storyScroll} : value);
          position.onerror=()=>resolve(value);
        };
        request.onerror = () => reject(request.error);
      });
    },
    write(value) {
      const snapshot = structuredClone(value);
      pending = pending.catch(() => {}).then(async () => {
        const db = await open();
        return new Promise((resolve, reject) => {
          const tx = db.transaction('sessions', 'readwrite');
          tx.objectStore('sessions').put(snapshot, 'current');
          tx.objectStore('sessions').put(snapshot.storyScroll, 'position');
          tx.oncomplete = resolve;
          tx.onerror = () => reject(tx.error);
          tx.onabort = () => reject(tx.error || new Error('Saving was interrupted.'));
        });
      });
      return pending;
    },
    async position(value) {
      await pending.catch(()=>{});
      const db=await open();
      return new Promise((resolve,reject)=>{
        const tx=db.transaction('sessions','readwrite');
        tx.objectStore('sessions').put(value,'position');
        tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);
      });
    }
  };
})(globalThis);
