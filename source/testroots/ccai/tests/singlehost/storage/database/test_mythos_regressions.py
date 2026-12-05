"""
.. module:: test_mythos_regressions
    :platform: Darwin, Linux, Unix, Windows
    :synopsis: Regression tests for the December 2026 Mythos findings MYT-011, MYT-461 and MYT-462.

    No database server is contacted: SQLAlchemy engines are created lazily and the parsed URL is
    inspected with :func:`sqlalchemy.engine.make_url`.

.. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"

from unittest import mock

from sqlalchemy.engine import make_url

from ccai.storage.database import dbconnection, dbio
from ccai.storage.database.dbconnection import (
    BasicSocketDatabaseConnectionFactory,
    BasicTcpDatabaseConnectionFactory,
)


def _make_basic_credential(*, username: str = "ubuntu", password: str = "secret") -> mock.MagicMock:
    """
        Build a :class:`BasicCredential`-shaped mock that passes ``isinstance`` checks.

        :param username: Username exposed by the mock.
        :param password: Password exposed by the mock.

        :returns: Mock object of ``spec=BasicCredential``.
    """
    from ccai.credentials.basiccredential import BasicCredential

    cred = mock.MagicMock(spec=BasicCredential)
    cred.username = username
    cred.password = password
    return cred


def _make_socket_profile(*, dbname="primary_db", socket_path="/var/run/postgresql") -> mock.MagicMock:
    """
        Build a stand-in socket database profile.

        :param dbname: Value for ``dbname``.
        :param socket_path: Value for ``socket``.

        :returns: Mock object exposing the profile attributes.
    """
    profile = mock.MagicMock()
    profile.identifier = "mythos-socket"
    profile.category = "basic-socket"
    profile.dbtype = "postgresql"
    profile.dbname = dbname
    profile.socket = socket_path
    profile.credential = "basic-login"
    return profile


def _make_tcp_profile(*, dbname="app", host="dbhost", port=5432) -> mock.MagicMock:
    """
        Build a stand-in TCP database profile.

        :param dbname: Value for ``dbname``.
        :param host: Value for ``host``.
        :param port: Value for ``port``.

        :returns: Mock object exposing the profile attributes.
    """
    profile = mock.MagicMock()
    profile.identifier = "mythos-tcp"
    profile.category = "basic-tcp"
    profile.dbtype = "postgresql"
    profile.dbname = dbname
    profile.host = host
    profile.port = port
    profile.credential = "basic-login"
    return profile


def test_myt011_open_network_attached_database_echo_can_be_disabled() -> None:
    """
        Verify that ``open_network_attached_database`` lets the caller turn SQL echo off.
    """
    profile = _make_tcp_profile()
    cred_manager = mock.MagicMock()
    cred_manager.credentials = {"basic-login": _make_basic_credential()}

    dbconnection.DATABASE_CONNECTION_FACTORIES.pop("mythos-tcp", None)
    try:
        engine = dbio.open_network_attached_database(profile, cred_manager, echo=False)
        try:
            assert not engine.echo, f"engine.echo={engine.echo!r}"
        finally:
            engine.dispose()
    finally:
        dbconnection.DATABASE_CONNECTION_FACTORIES.pop("mythos-tcp", None)
    return


def test_myt011_create_and_reset_forward_echo() -> None:
    """
        Verify that ``create_network_attached_database`` and ``reset_network_attached_database``
        forward the caller's ``echo`` choice to the connection factory.
    """
    profile = _make_tcp_profile(dbname="mythos_db")
    cred_manager = mock.MagicMock()
    orm_metadata = mock.MagicMock()
    orm_metadata.sorted_tables = []

    conn_factory = mock.MagicMock()
    with mock.patch.object(dbio, "create_database_connection_factory", return_value=conn_factory), \
         mock.patch.object(dbio, "database_exists", return_value=True):
        dbio.create_network_attached_database(profile, cred_manager, orm_metadata, echo=False)
        conn_factory.create_engine.assert_called_once_with(dbname="mythos_db", echo=False)

        conn_factory.create_engine.reset_mock()
        dbio.reset_network_attached_database(profile, cred_manager, orm_metadata, echo=False)
        conn_factory.create_engine.assert_called_once_with(dbname="mythos_db", echo=False)
    return


def test_myt011_open_network_attached_database_does_not_echo_by_default() -> None:
    """
        Verify that ``open_network_attached_database`` creates a non-echoing engine by default (D33).
    """
    profile = _make_tcp_profile()
    cred_manager = mock.MagicMock()
    cred_manager.credentials = {"basic-login": _make_basic_credential()}

    dbconnection.DATABASE_CONNECTION_FACTORIES.pop("mythos-tcp", None)
    try:
        engine = dbio.open_network_attached_database(profile, cred_manager)
        try:
            assert not engine.echo, f"engine.echo={engine.echo!r}"
        finally:
            engine.dispose()
    finally:
        dbconnection.DATABASE_CONNECTION_FACTORIES.pop("mythos-tcp", None)
    return


def test_myt011_factory_create_engine_default_is_not_echo() -> None:
    """
        Verify that the factories' ``create_engine`` defaults do not echo SQL, and ``echo=True`` is
        still honoured when asked for.
    """
    socket_factory = BasicSocketDatabaseConnectionFactory(
        "mythos-socket", dbprofile=_make_socket_profile(), credential=_make_basic_credential())
    tcp_factory = BasicTcpDatabaseConnectionFactory(
        "mythos-tcp", dbprofile=_make_tcp_profile(), credential=_make_basic_credential())

    for factory in (socket_factory, tcp_factory):
        engine = factory.create_engine()
        try:
            assert not engine.echo, f"engine.echo={engine.echo!r}"
        finally:
            engine.dispose()

        engine = factory.create_engine(echo=True)
        try:
            assert engine.echo is True
        finally:
            engine.dispose()
    return


def test_myt011_create_and_reset_do_not_echo_by_default() -> None:
    """
        Verify that ``create_network_attached_database`` and ``reset_network_attached_database``
        ask the factory for a non-echoing engine by default and forward ``echo=True`` when asked.
    """
    profile = _make_tcp_profile(dbname="mythos_db")
    cred_manager = mock.MagicMock()
    orm_metadata = mock.MagicMock()
    orm_metadata.sorted_tables = []

    conn_factory = mock.MagicMock()
    with mock.patch.object(dbio, "create_database_connection_factory", return_value=conn_factory), \
         mock.patch.object(dbio, "database_exists", return_value=True):
        dbio.create_network_attached_database(profile, cred_manager, orm_metadata)
        conn_factory.create_engine.assert_called_once_with(dbname="mythos_db", echo=False)

        conn_factory.create_engine.reset_mock()
        dbio.reset_network_attached_database(profile, cred_manager, orm_metadata)
        conn_factory.create_engine.assert_called_once_with(dbname="mythos_db", echo=False)

        conn_factory.create_engine.reset_mock()
        dbio.reset_network_attached_database(profile, cred_manager, orm_metadata, echo=True)
        conn_factory.create_engine.assert_called_once_with(dbname="mythos_db", echo=True)
    return


def test_myt461_socket_profile_without_socket_has_no_host_none() -> None:
    """
        Verify that a socket profile without a socket path does not render ``host=None``.
    """
    factory = BasicSocketDatabaseConnectionFactory(
        "mythos-socket", dbprofile=_make_socket_profile(socket_path=None), credential=_make_basic_credential())

    url = make_url(factory.format_connection_string())
    assert "host" not in url.query, str(url)
    assert url.database == "primary_db"
    return


def test_myt461_missing_dbname_is_not_the_literal_none() -> None:
    """
        Verify that a profile without a database name does not render the literal ``None``.
    """
    socket_factory = BasicSocketDatabaseConnectionFactory(
        "mythos-socket", dbprofile=_make_socket_profile(dbname=None), credential=_make_basic_credential())
    tcp_factory = BasicTcpDatabaseConnectionFactory(
        "mythos-tcp", dbprofile=_make_tcp_profile(dbname=None), credential=_make_basic_credential())

    socket_url = make_url(socket_factory.format_connection_string())
    assert socket_url.database in (None, ""), str(socket_url)
    assert socket_url.query.get("host") == "/var/run/postgresql"

    tcp_url = make_url(tcp_factory.format_connection_string())
    assert tcp_url.database in (None, ""), str(tcp_url)
    assert tcp_url.host == "dbhost"
    assert tcp_url.port == 5432
    return


def test_myt462_tcp_password_with_reserved_characters() -> None:
    """
        Verify that reserved URL characters in a TCP credential survive URL parsing.
    """
    for username, password in (("user", "p@ss"), ("user", "ab%41c"), ("user", "x/y#z?w"), ("us:er@", "p:w")):
        factory = BasicTcpDatabaseConnectionFactory(
            "mythos-tcp", dbprofile=_make_tcp_profile(),
            credential=_make_basic_credential(username=username, password=password))

        url = make_url(factory.format_connection_string())
        assert url.username == username, f"username {username!r} parsed as {url.username!r}"
        assert url.password == password, f"password parsed wrongly for case {username!r}"
        assert url.host == "dbhost", f"case {username!r} gave host {url.host!r}"
        assert url.port == 5432
        assert url.database == "app"
    return


def test_myt462_socket_password_with_reserved_characters() -> None:
    """
        Verify that reserved URL characters in a socket credential survive URL parsing.
    """
    factory = BasicSocketDatabaseConnectionFactory(
        "mythos-socket", dbprofile=_make_socket_profile(),
        credential=_make_basic_credential(username="user", password="p@ss/#?"))

    url = make_url(factory.format_connection_string())
    assert url.username == "user"
    assert url.password == "p@ss/#?", "password parsed wrongly"
    assert url.database == "primary_db"
    assert url.query.get("host") == "/var/run/postgresql"
    return
