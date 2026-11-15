import unittest
import socket

from map_server import DEFAULT_PORT, bind_available_server


class MapServerTests(unittest.TestCase):
    def test_default_port_skips_8765(self):
        self.assertEqual(DEFAULT_PORT, 8766)

    def test_bind_available_server_skips_busy_port(self):
        blocker = socket.socket()
        blocker.bind(('127.0.0.1', 0))
        blocker.listen(1)
        busy_port = blocker.getsockname()[1]
        server = None
        try:
            server, selected_port = bind_available_server(busy_port, attempts=20)
            self.assertGreater(selected_port, busy_port)
        finally:
            if server is not None:
                server.server_close()
            blocker.close()


if __name__ == '__main__':
    unittest.main()
