import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from logline_server import main


def run_session(tmp_path, *commands):
    header = {
        'hostname': 'test', 'path': '/app.log',
        'prefix': {'length': 3, 'sha1': main.sha1_b64(b'abc')},
        'auth': {'client_token': 'fixture'},
    }
    conf = SimpleNamespace(
        destination_directory=tmp_path,
        client_token_hashes=[main.sha1_hex(b'fixture')],
    )
    messages = [('logline-agent-v1', header, None), *commands, main.ConnectionClosed()]
    writer = Mock(drain=AsyncMock())
    with patch.object(main, 'recv_command', side_effect=messages):
        asyncio.run(main.handle_client(conf, None, writer))
    return tmp_path / 'test' / 'app.log'


@pytest.mark.parametrize('commands', [
    [],
    [('unexpected', {}, b'')],
    [('data', {'offset': 0}, b'')],
    [('data', {'offset': 1}, b'abc')],
    [('data', {'offset': 0, 'compression': 'gzip'}, b'bad')],
])
def test_failure_before_first_write(tmp_path, commands):
    assert not run_session(tmp_path, *commands).exists()


def test_creation_and_resume(tmp_path):
    path = run_session(tmp_path, ('data', {'offset': 0}, b'abc'))
    assert path.read_bytes() == b'abc'
    run_session(tmp_path, ('data', {'offset': 3}, b'def'))
    assert path.read_bytes() == b'abcdef'
