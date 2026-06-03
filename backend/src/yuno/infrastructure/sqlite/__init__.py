"""SQLite persistence — implements the repository/store ports with SQLModel.

The database is a detail behind the ports (clean-architecture): the domain never
imports anything here, and these adapters can be swapped for Postgres without
touching inner layers. Mappers keep ORM rows out of the domain.
"""
