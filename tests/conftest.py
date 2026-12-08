class FakeSSH:

    def __init__(self, responses: dict[str, tuple[str, str, int]]):
        self.responses = responses
        self.calls: list[str] = []
        self.timeouts: list[int | None] = []

    async def run(self, cmd: str, timeout: int | None = None) -> tuple[str, str, int]:
        self.calls.append(cmd)
        self.timeouts.append(timeout)
        for key, resp in self.responses.items():
            if key in cmd:
                return resp
        raise AssertionError(f"Beklenmeyen komut: {cmd}")


import keyring
import keyring.backend
import pytest


class MemoryKeyring(keyring.backend.KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.store = {}

    def get_password(self, service, username):
        return self.store.get((service, username))

    def set_password(self, service, username, password):
        self.store[(service, username)] = password

    def delete_password(self, service, username):
        if (service, username) not in self.store:
            raise keyring.errors.PasswordDeleteError("yok")
        del self.store[(service, username)]


@pytest.fixture(autouse=True)
def memory_keyring():
    previous = keyring.get_keyring()
    kr = MemoryKeyring()
    keyring.set_keyring(kr)
    yield kr
    keyring.set_keyring(previous)


@pytest.fixture(autouse=True)
def isolated_jobs_file(tmp_path, monkeypatch):
    from app import jobs
    monkeypatch.setattr(jobs, "JOBS_FILE", tmp_path / "no-jobs.json")
