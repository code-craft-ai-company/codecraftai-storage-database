"""
.. module:: dbconnection
    :platform: Darwin, Linux, Unix, Windows
    :synopsis: Contains helper functions for working with specific databases

.. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2025, Code Craft AI LLC"
__credits__ = []
__version__ = "1.0.0"

from typing import Optional

import logging
import os

from urllib.parse import quote

from sqlalchemy import create_engine
from sqlalchemy.engine.base import Engine as SqlEngine

from ccai.errors.exceptions import ConfigurationError

from ccai.credentials.basecredential import BaseCredential
from ccai.credentials.basiccredential import BasicCredential
from ccai.credentials.credentialmanager import CredentialManager

from ccai.dataprofiles.databasebasicsocketprofile import DatabaseBasicSocketProfile
from ccai.dataprofiles.databasebasictcpprofile import DatabaseBasicTcpProfile


logger = logging.getLogger()


class DatabaseConnectionFactory:
    """
        Base factory that provides a consistent interface for database engines.
    """

    def __init__(self, profile_name: str, *, dbprofile: DatabaseBasicSocketProfile, credential: BaseCredential):
        """
            Store the identifying profile information and credential for the factory.

            :param profile_name: Name of the profile that created the factory.
            :param dbprofile: Database profile that contains the connection parameters.
            :param credential: Credential object used when creating connections.
        """
        self._profile_name = profile_name
        self._dbprofile = dbprofile
        self._credential = credential
        return
    
    @property
    def credential(self) -> BaseCredential:
        """
            Return the credential object backing this factory.
        """
        return self._credential
    
    @property
    def dbprofile(self) -> DatabaseBasicSocketProfile:
        """
            Return the database profile associated with this factory.
        """
        return self._dbprofile
    
    @property
    def profile_name(self) -> str:
        """
            Return the identifier for the originating database profile.
        """
        return self._profile_name

    def create_engine(self, *, dbname=None, echo=False) -> SqlEngine:
        """
            Placeholder that derived types must implement in order to create engines.

            :param dbname: Optional name of the database to connect to.
            :param echo: Flag forwarded to SQLAlchemy for logging emitted SQL and its bound parameters
                         (default ``False``, statements can carry secrets).

            :raises: NotImplementedError
        """
        errmsg = "The 'create_engine' method must be overloaded by 'DatabaseConnectionFactory' derived types."
        raise NotImplementedError(errmsg)
    

    def format_connection_string(self, dbname: Optional[str] = None) -> str:
        """
            Placeholder that derived types must implement to format a connection string.

            :param dbname: Optional database name override for the profile default.

            :raises: NotImplementedError
        """
        errmsg = "The 'format_connection_string' method must be overloaded by 'DatabaseConnectionFactory' derived types."
        raise NotImplementedError(errmsg)


class BasicSocketDatabaseConnectionFactory(DatabaseConnectionFactory):
    """
        Create SQLAlchemy engines against socket-based database endpoints.
    """

    def __init__(self, profile_name: str, *, dbprofile: DatabaseBasicSocketProfile, credential: BaseCredential):
        """
            Initialize the factory with the socket profile and credential details.

            :param profile_name: Name of the profile that created the factory.
            :param dbprofile: Socket based database profile backing the factory.
            :param credential: Credential containing the user information required for login.
        """
        super().__init__(profile_name, dbprofile=dbprofile, credential=credential)
        return

    def create_engine(self, *, dbname=None, echo=False) -> SqlEngine:
        """
            Create a SQLAlchemy engine using pipe based connectivity.

            :param dbname: Optional database name override for the profile default.
            :param echo: Flag forwarded to SQLAlchemy for logging emitted SQL and its bound parameters
                         (default ``False``, statements can carry secrets).

            :returns: SQLAlchemy engine instance for the configured socket profile.
            :raises: ConfigurationError
        """

        if dbname is None and self.dbprofile.dbname is not None:
            dbname = self.dbprofile.dbname

        if dbname is None:
            warnmsg = "BasicSocketDatabaseConnectionFactory.create_engine: dbname was None."
            logger.warn(warnmsg)

        if isinstance(self.credential, BasicCredential):
            connstr = self.format_connection_string(dbname=dbname)
            dbengine = create_engine(connstr, echo=echo)
        else:
            errmsg = (
                "BasicSocketDatabaseConnectionFactory requires a BasicCredential to "
                "create an engine."
            )
            raise ConfigurationError(errmsg)

        return dbengine

    def get_connection_scheme(self):
        """
            Return the SQLAlchemy connection scheme for the configured database profile.

            :returns: SQLAlchemy connection scheme string.
            :raises: ConfigurationError
        """

        conn_scheme = None

        if self.dbprofile.dbtype == "postgresql":
            try:
                import psycopg2  # noqa: F401
            except ImportError:
                errmsg_lines = [
                    "In order to create a postgresql database engine, you must install the following dependencies.",
                    "DEPENDENCIES",
                    "    psycopg2",
                ]
                errmsg = os.linesep.join(errmsg_lines)
                raise ConfigurationError(errmsg)

            conn_scheme = "postgresql+psycopg2"
        else:
            errmsg = "Unsupported database type '{}' for database profile '{}'. Only 'postgresql' is currently supported.".format(
                self.dbprofile.dbtype, self.profile_name)
            raise ConfigurationError(errmsg)

        return conn_scheme

    def format_connection_string(self, dbname: Optional[str] = None) -> str:
        """
            Build a connection string for pipe based access.

            :param dbname: Optional database name override for the profile default.

            :returns: Connection string usable by SQLAlchemy.
            :raises: ConfigurationError
        """

        conn_scheme: str = self.get_connection_scheme()

        socket_path: str = self.dbprofile.socket

        if not isinstance(self.credential, BasicCredential):
            errmsg = (
                "BasicSocketDatabaseConnectionFactory requires a BasicCredential to "
                "format the connection string."
            )
            raise ConfigurationError(errmsg)

        credobj: BasicCredential = self.credential

        # Percent-encode the user information so reserved characters such as '@', '/', '#'
        # or '%' in a password cannot change how the URL is parsed.
        username = quote(str(credobj.username), safe="")
        password = quote(str(credobj.password), safe="")

        if dbname is None:
            dbname = self.dbprofile.dbname

        # A missing database name or socket path is omitted rather than rendered as the
        # literal 'None'; libpq then applies its own defaults.
        conn_str = f"{conn_scheme}://{username}:{password}@/"
        if dbname is not None:
            conn_str += f"{dbname}"
        if socket_path is not None:
            conn_str += f"?host={quote(str(socket_path), safe='/')}"

        return conn_str


class BasicTcpDatabaseConnectionFactory(DatabaseConnectionFactory):
    """
        Create SQLAlchemy engines against TCP-based database endpoints.
    """

    def __init__(self, profile_name: str, *, dbprofile: DatabaseBasicTcpProfile, credential: BaseCredential):
        """
            Initialize the factory for TCP database connectivity.

            :param profile_name: Name of the profile used to create the factory.
            :param dbprofile: TCP database profile backing the factory.
            :param credential: Credential containing the user information required for login.
        """
        super().__init__(profile_name, dbprofile=dbprofile, credential=credential)
        return

    @property
    def dbprofile(self) -> DatabaseBasicTcpProfile:
        """
            Return the TCP-specific database profile for this factory.
        """
        return self._dbprofile

    def create_engine(self, *, dbname=None, echo=False) -> SqlEngine:
        """
            Create a SQLAlchemy engine using TCP connectivity.

            :param dbname: Optional database name override for the profile default.
            :param echo: Flag forwarded to SQLAlchemy for logging emitted SQL and its bound parameters
                         (default ``False``, statements can carry secrets).

            :returns: SQLAlchemy engine instance for the configured TCP profile.
            :raises: ConfigurationError
        """

        # If the database type we are creating an engine for is postgresql, make sure
        # we can import all of the postgresql dependencies.
        if self.dbprofile.dbtype == 'postgresql':
            try:
                import psycopg2
            except ImportError:
                errmsg_lines = [
                    "In order to create a postgresql database engine, you must install the following dependencies.",
                    "DEPENDENCIES",
                    "    psycopg2"
                ]
                errmsg = os.linesep.join(errmsg_lines)
                raise ConfigurationError(errmsg)

        if dbname is None and self.dbprofile.dbname is not None:
            dbname = self.dbprofile.dbname

        if dbname is None:
            warnmsg = "BasicTcpDatabaseConnectionFactory.create_engine: dbname was None."
            logger.warn(warnmsg)

        if isinstance(self.credential, BasicCredential):
            connstr = self.format_connection_string(dbname=dbname)
            dbengine = create_engine(connstr, echo=echo)
        else:
            errmsg = (
                "BasicTcpDatabaseConnectionFactory requires a BasicCredential to "
                "create an engine."
            )
            raise ConfigurationError(errmsg)

        return dbengine
    
    def get_connection_scheme(self):
        """
            Return the SQLAlchemy connection scheme based on the profile type.

            :returns: SQLAlchemy connection scheme string.
            :raises: ConfigurationError
        """

        conn_scheme = None

        # If the database type we are creating an engine for is postgresql, make sure
        # we can import all of the postgresql dependencies.
        if self.dbprofile.dbtype == 'postgresql':
            try:
                import psycopg2
            except ImportError:
                errmsg_lines = [
                    "In order to create a postgresql database engine, you must install the following dependencies.",
                    "DEPENDENCIES",
                    "    psycopg2"
                ]
                errmsg = os.linesep.join(errmsg_lines)
                raise ConfigurationError(errmsg)
            
            conn_scheme = "postgresql+psycopg2"
        else:
            errmsg = "Unsupported database type '{}' for database profile '{}'. Only 'postgresql' is currently supported.".format(
                self.dbprofile.dbtype, self.profile_name)
            raise ConfigurationError(errmsg)

        return conn_scheme

    def format_connection_string(self, dbname: Optional[str]=None) -> str:
        """
            Construct a TCP connection string with optional database name override.

            :param dbname: Optional database name override for the profile default.

            :returns: Connection string usable by SQLAlchemy.
        """
        
        conn_str = None

        conn_scheme: str = self.get_connection_scheme()
        host: str = self.dbprofile.host
        port: str = self.dbprofile.port
        
        if isinstance(self.credential, BasicCredential):
            credobj: BasicCredential = self.credential

            # Percent-encode the user information so reserved characters such as '@', '/',
            # '#' or '%' in a password cannot change how the URL is parsed.
            username = quote(str(credobj.username), safe="")
            password = quote(str(credobj.password), safe="")

            conn_str = f"{conn_scheme}://{username}:{password}@{host}:{port}"

            if dbname is None:
                dbname = self.dbprofile.dbname

            # A missing database name is omitted rather than rendered as the literal 'None'.
            if dbname is not None:
                conn_str += f"/{dbname}"

        return conn_str


DATABASE_CONNECTION_FACTORIES = {}


def create_database_connection_factory(dbprofile: DatabaseBasicSocketProfile, cred_manager: CredentialManager) -> DatabaseConnectionFactory:
    """
        Return a cached or newly created factory matching the supplied profile.

        :param dbprofile: Profile describing the database connection parameters.
        :param cred_manager: Credential manager providing database credentials.

        :returns: Cached or newly constructed database connection factory.
        :raises: ConfigurationError
    """

    global DATABASE_CONNECTION_FACTORIES

    conn_factory = None

    profile_name = dbprofile.identifier

    if profile_name in DATABASE_CONNECTION_FACTORIES:
        conn_factory = DATABASE_CONNECTION_FACTORIES[profile_name]
    
    else:

        credential_name = dbprofile.credential

        credential: BaseCredential = cred_manager.credentials[credential_name]

        category = dbprofile.category
        if category == "basic-socket":
            conn_factory = BasicSocketDatabaseConnectionFactory(profile_name, dbprofile=dbprofile, credential=credential)
        elif category == "basic-tcp":
            conn_factory = BasicTcpDatabaseConnectionFactory(profile_name, dbprofile=dbprofile, credential=credential)
        else:
            errmsg = "Unknown database connection type. profile_name={} category={}".format(
                profile_name, category)
            raise ConfigurationError(errmsg)

        DATABASE_CONNECTION_FACTORIES[profile_name] = conn_factory

    return conn_factory
