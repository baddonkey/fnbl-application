"""A Tika server used by this application only.

The tika package shares one server between all applications (port 9998) and on Windows
opens it to the network. So the server is started here instead: bound to 127.0.0.1, on a
free port, when the first file needs it, and stopped together with the application.
"""

import atexit
import logging
import os
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

# Never let the package start a server on its own. Read by tika at import.
os.environ["TIKA_CLIENT_ONLY"] = "True"

from tika import parser, tika  # noqa: E402

logger = logging.getLogger(__name__)

HOST = "127.0.0.1"
DATA_DIR = Path.home() / ".fnbl-application" / "tika"
# The URL built into the package is plain http
JAR_URL = (
    "https://repo1.maven.org/maven2/org/apache/tika/tika-server-standard/"
    f"{tika.TikaVersion}/tika-server-standard-{tika.TikaVersion}.jar"
)
START_TIMEOUT_SECONDS = 60


class TikaServer:
    def __init__(self, directory: Path = DATA_DIR):
        self._directory = directory
        self._process: subprocess.Popen | None = None
        self._endpoint = ""
        self._lock = threading.Lock()

    @property
    def endpoint(self) -> str:
        return self._endpoint

    def parse(self, path: Path) -> dict:
        """The text as "content", and the "metadata"."""
        with self._lock:
            if self._process is None or self._process.poll() is not None:
                self._start()
        return parser.from_file(str(path), serverEndpoint=self._endpoint)

    def stop(self):
        process, self._process = self._process, None
        if process and process.poll() is None:
            process.kill()  # stateless, nothing to shut down gracefully
            process.wait(5)
            logger.info("Tika server stopped")

    def _start(self):
        jar = self._provide_jar()
        with socket.socket() as probe:
            probe.bind((HOST, 0))
            port = probe.getsockname()[1]

        with (self._directory / "tika-server.log").open("w") as log:
            process = subprocess.Popen(
                # noFork: a single process, so stopping it leaves nothing behind
                ["java", "-Djava.awt.headless=true", "-jar", str(jar),
                 "--host", HOST, "--port", str(port), "--noFork"],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        self._process = process
        self._endpoint = f"http://{HOST}:{port}"

        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        while time.monotonic() < deadline and process.poll() is None:
            try:
                with opener.open(f"{self._endpoint}/version", timeout=2):
                    logger.info("Tika server started at %s", self._endpoint)
                    return
            except OSError:
                time.sleep(0.2)
        self.stop()
        raise RuntimeError(f"Tika server did not start, see {self._directory / 'tika-server.log'}")

    def _provide_jar(self) -> Path:
        """An own copy of the server, downloaded once and verified by its checksum."""
        self._directory.mkdir(parents=True, exist_ok=True)
        jar = self._directory / f"tika-server-{tika.TikaVersion}.jar"
        if not jar.is_file():
            logger.info("Downloading the Tika server %s", tika.TikaVersion)
            download = jar.with_suffix(".part")
            tika.getRemoteJar(JAR_URL, str(download))
            if not tika.checkJarSig(JAR_URL, str(download)):
                raise RuntimeError("The downloaded Tika server is damaged")
            download.replace(jar)
        return jar


tika_server = TikaServer()
atexit.register(tika_server.stop)
