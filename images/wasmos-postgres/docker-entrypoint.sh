#!/bin/bash
set -Eeuo pipefail

# usage: file_env VAR [DEFAULT]
#    ie: file_env 'XYZ_DB_PASSWORD' 'example'
# (will allow for "$XYZ_DB_PASSWORD_FILE" to fill in the value of
#  "$XYZ_DB_PASSWORD" from a file, especially for Docker's secrets feature)
file_env() {
	local var="$1"
	local fileVar="${var}_FILE"
	local def="${2:-}"
	if [ "${!var:-}" ] && [ "${!fileVar:-}" ]; then
		printf >&2 'error: both %s and %s are set (but are exclusive)\n' "$var" "$fileVar"
		exit 1
	fi
	local val="$def"
	if [ "${!var:-}" ]; then
		val="${!var}"
	elif [ "${!fileVar:-}" ]; then
		val="$(< "${!fileVar}")"
	fi
	export "$var"="$val"
	unset "$fileVar"
}

# Prepend `postgres` if the first argument is a flag (e.g. `-c shared_buffers=256MB`).
if [ "${1:-}" = "" ] || [ "${1#-}" != "$1" ]; then
	set -- postgres "$@"
fi

# Pass through any non-postgres command (e.g. `/bin/bash`, `psql`, `pg_dump`).
if [ "$1" != 'postgres' ]; then
	exec "$@"
fi

# Check whether the user is asking for help/version/config-check only.
for arg in "$@"; do
	case "$arg" in
		--help|-h|--version|-V|--describe-config|-C)
			exec "$@"
			;;
	esac
done

export PGDATA="${PGDATA:-/var/lib/postgresql/data}"
mkdir -p "$PGDATA" /var/run/postgresql
chmod 0700 "$PGDATA" || true
chmod 1777 /var/run/postgresql || true

if [ ! -s "$PGDATA/PG_VERSION" ]; then
	file_env 'POSTGRES_USER' 'postgres'
	file_env 'POSTGRES_PASSWORD'
	file_env 'POSTGRES_DB' "$POSTGRES_USER"
	file_env 'POSTGRES_INITDB_ARGS'
	file_env 'POSTGRES_HOST_AUTH_METHOD'

	if [ -z "$POSTGRES_PASSWORD" ]; then
		if [ "${POSTGRES_HOST_AUTH_METHOD:-}" = 'trust' ]; then
			cat >&2 <<-'EOWARN'
				********************************************************************************
				WARNING: POSTGRES_HOST_AUTH_METHOD has been set to "trust". This will allow
				         anyone with access to the Postgres port to access your database without
				         a password, even if POSTGRES_PASSWORD is set. See PostgreSQL
				         documentation about "trust":
				         https://www.postgresql.org/docs/current/auth-trust.html
				********************************************************************************
			EOWARN
		else
			cat >&2 <<-'EOE'
				Error: Database is uninitialized and superuser password is not specified.
				       You must specify POSTGRES_PASSWORD to a non-empty value for the
				       superuser. For example, "-e POSTGRES_PASSWORD=password" on "wasmos run".

				       You may also use "POSTGRES_HOST_AUTH_METHOD=trust" to allow all
				       connections without a password. This is *not* recommended.
			EOE
			exit 1
		fi
	fi

	authMethod="${POSTGRES_HOST_AUTH_METHOD:-scram-sha-256}"
	initdbArgs=(
		--username="$POSTGRES_USER"
		--encoding=UTF8
		--auth-host="$authMethod"
		--auth-local="$authMethod"
	)

	# PostgreSQL 17+ provides the built-in C.UTF-8 locale provider (no glibc locale tables needed).
	if [ "${PG_MAJOR:-19}" -ge 17 ] 2>/dev/null; then
		initdbArgs+=(--locale-provider=builtin --builtin-locale=C.UTF-8)
	else
		initdbArgs+=(--locale=C)
	fi

	if [ -n "${POSTGRES_INITDB_WALDIR:-}" ]; then
		mkdir -p "$POSTGRES_INITDB_WALDIR"
		initdbArgs+=(--waldir "$POSTGRES_INITDB_WALDIR")
	fi

	pwfile=""
	cleanup_pwfile() {
		if [ -n "$pwfile" ] && [ -f "$pwfile" ]; then
			rm -f "$pwfile"
		fi
	}
	trap cleanup_pwfile EXIT

	if [ -n "$POSTGRES_PASSWORD" ]; then
		pwfile="$(mktemp /tmp/pgpw.XXXXXX)"
		chmod 0600 "$pwfile"
		printf '%s\n' "$POSTGRES_PASSWORD" > "$pwfile"
		initdbArgs+=(--pwfile="$pwfile")
	fi

	if [ -n "${POSTGRES_INITDB_ARGS:-}" ]; then
		# shellcheck disable=SC2206
		extraArgs=( $POSTGRES_INITDB_ARGS )
		initdbArgs+=("${extraArgs[@]}")
	fi

	initdb -D "$PGDATA" "${initdbArgs[@]}"
	cleanup_pwfile
	trap - EXIT

	# Listen on all interfaces and keep the Unix socket in /var/run/postgresql.
	{
		echo ""
		echo "# WasmOS container defaults"
		echo "listen_addresses = '*'"
		echo "unix_socket_directories = '/var/run/postgresql'"
	} >> "$PGDATA/postgresql.conf"

	# Allow remote/published-port connections using the configured auth method.
	{
		echo ""
		echo "host all all all $authMethod"
	} >> "$PGDATA/pg_hba.conf"

	hasInitScripts=false
	if [ -d /docker-entrypoint-initdb.d ]; then
		for f in /docker-entrypoint-initdb.d/*; do
			if [ -e "$f" ]; then
				hasInitScripts=true
				break
			fi
		done
	fi

	if [ "$POSTGRES_DB" != 'postgres' ] || [ "$hasInitScripts" = true ]; then
		# Start a temporary local-only server to create POSTGRES_DB and run init scripts.
		PGUSER="$POSTGRES_USER" pg_ctl -D "$PGDATA" \
			-o "-c listen_addresses='' -c unix_socket_directories=/var/run/postgresql" \
			-w start

		export PGHOST=/var/run/postgresql
		export PGUSER="$POSTGRES_USER"
		if [ -n "$POSTGRES_PASSWORD" ]; then
			export PGPASSWORD="$POSTGRES_PASSWORD"
		fi

		if [ "$POSTGRES_DB" != 'postgres' ]; then
			escapedDb="$(printf '%s' "$POSTGRES_DB" | sed 's/"/""/g')"
			psql -v ON_ERROR_STOP=1 --dbname postgres \
				-c "CREATE DATABASE \"$escapedDb\";"
		fi

		if [ "$hasInitScripts" = true ]; then
			for f in /docker-entrypoint-initdb.d/*; do
				case "$f" in
					*.sh)
						if [ -x "$f" ]; then
							echo "$0: running $f"
							"$f"
						else
							echo "$0: sourcing $f"
							# shellcheck source=/dev/null
							. "$f"
						fi
						;;
					*.sql)
						echo "$0: running $f"
						psql -v ON_ERROR_STOP=1 --dbname "$POSTGRES_DB" -f "$f"
						;;
					*.sql.gz)
						echo "$0: running $f"
						gunzip -c "$f" | psql -v ON_ERROR_STOP=1 --dbname "$POSTGRES_DB"
						;;
					*.sql.xz)
						echo "$0: running $f"
						xzcat "$f" | psql -v ON_ERROR_STOP=1 --dbname "$POSTGRES_DB"
						;;
					*.sql.zst)
						echo "$0: running $f"
						zstd -dc "$f" | psql -v ON_ERROR_STOP=1 --dbname "$POSTGRES_DB"
						;;
					*)
						echo "$0: ignoring $f"
						;;
				esac
			done
		fi

		unset PGPASSWORD PGHOST PGUSER
		pg_ctl -D "$PGDATA" -m fast -w stop
	fi

	echo "PostgreSQL init process complete; ready for start up."
fi

exec "$@"
