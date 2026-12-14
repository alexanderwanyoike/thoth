from thoth.glib_loop import call_on_main_loop
from thoth.programs import WentBack
from thoth.way_in.client import Client
from thoth.way_in.service_reports import ServiceReports


class ServiceHistory:
    def __init__(self, client: Client, reports: ServiceReports) -> None:
        self._client = client
        self._reports = reports

    def take_back(self, session: str, message: str) -> None:
        self._client.take_back(session, message)
        self._refresh(session)

    def go_back(self, session: str, message: str, questions: int) -> WentBack:
        result = self._client.go_back(session, message, questions)
        if result.past is not None:
            self._refresh(session)
        return result

    def archive(self, session: str) -> None:
        self._client.archive(session)
        call_on_main_loop(lambda: self._reports.history_changed(session))

    def create_project(self, name: str, folder: str) -> None:
        self._client.create_project(name, folder)
        call_on_main_loop(self._reports.history_changed)

    def remove_project(self, folder: str) -> None:
        self._client.remove_project(folder)
        call_on_main_loop(self._reports.history_changed)

    def delete(self, session: str) -> None:
        self._client.delete(session)
        call_on_main_loop(lambda: self._reports.removed(session))

    def _refresh(self, session: str) -> None:
        call_on_main_loop(lambda: self._reports.refreshed(session))
