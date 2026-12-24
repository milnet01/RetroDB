"""PASS-59-845 (medium finding): a log folder that cannot be written at midnight does not
raise into the code that logged."""

import logging

import log_manager


def test_a_failed_rollover_keeps_logging_to_the_old_file(monkeypatch, tmp_path):
    monkeypatch.setattr(log_manager, 'LOGS_DIR', str(tmp_path))
    monkeypatch.setattr(log_manager, 'get_logging_settings', dict)
    handler = log_manager.CategoryFileHandler('rom_tools')
    old_file = handler.file_handler.baseFilename
    handler.current_date = '2000-01-01'

    def refuse():
        raise OSError('disk full')
    monkeypatch.setattr(log_manager, 'ensure_logs_dir', refuse)
    monkeypatch.setattr(logging, 'raiseExceptions', False)

    record = logging.LogRecord('rom_tools', logging.INFO, __file__, 1,
                               'still here', None, None)
    record.request_id = '-'
    handler.handle(record)
    handler.file_handler.close()
    with open(old_file, encoding='utf-8') as f:
        assert 'still here' in f.read()
