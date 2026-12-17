"""Isolate test revisions from the local workspace."""

from engine import server
from engine.data import STATE
import os

server.STORE = STATE / ("browser-test-" + str(os.getpid()) + ".sqlite")
server.main()
