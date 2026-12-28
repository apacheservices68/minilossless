# Author: Banh Vinh (@apacheservices68)
"""
12272026 Reading, blurring and encoding of a video at the same time instead of one after the other. One thread reads
frames ahead and one gives finished frames to FFmpeg, while the caller works on the frame between them. Every frame
passes once and in order, so the result is the same, byte for byte. Few frames wait, or a 4K video fills the memory.
"""
import queue
import threading

WAITING = 3  # frames read ahead, and finished frames not yet taken by FFmpeg
END = object()


class ReadAhead:
    """Iterate over it for what `read()` returns until that is None. Leave the `with` block to stop the thread."""

    def __init__(self, read, waiting=WAITING):
        self._read, self._queue = read, queue.Queue(waiting)
        self._stop, self._error = threading.Event(), None
        self._thread = threading.Thread(target=self._run, name="frame reader", daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_error):
        self._stop.set()
        self._thread.join()

    def _put(self, item):
        while not self._stop.is_set():
            try:
                self._queue.put(item, timeout=0.05)
                return
            except queue.Full:
                pass

    def _run(self):
        try:
            while not self._stop.is_set():
                item = self._read()
                if item is None:
                    break
                self._put(item)
        except Exception as error:  # raised again in the thread that waits for the frames
            self._error = error
        self._put(END)

    def __iter__(self):
        while True:
            item = self._queue.get()
            if item is END:
                if self._error is not None:
                    raise self._error
                return
            yield item


class WriteBehind:
    """`put(...)` hands its arguments to `write` in another thread; an error there is raised by the next call here."""

    def __init__(self, write, waiting=WAITING):
        self._write, self._queue = write, queue.Queue(waiting)
        self._error = None
        self._thread = threading.Thread(target=self._run, name="frame writer", daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, kind, *_error):
        self.finish(quiet=True)

    def _run(self):
        while (item := self._queue.get()) is not END:
            if self._error is None:  # after an error only empty the queue, so that nobody waits for a place in it
                try:
                    self._write(*item)
                except Exception as error:
                    self._error = error

    def put(self, *item):
        if self._error is not None:
            raise self._error
        self._queue.put(item)

    def finish(self, quiet=False):
        """Wait until everything is written."""
        if self._thread.is_alive():
            self._queue.put(END)
            self._thread.join()
        if self._error is not None and not quiet:
            raise self._error
