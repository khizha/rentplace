
"""Generate synthetic Rentplace records in the configured MySQL database."""

import os
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from datetime import timedelta
from decimal import Decimal
from getpass import getpass
import random

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from django.db import connections, models, transaction
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone


# Compact embedded locality catalog; demonstration district/street names are synthetic.
GEOGRAPHY = [
    ('Baden-Württemberg', 'BW', ['Stuttgart']),
    ('Bayern', 'BY', ['München', 'Nürnberg']),
    ('Berlin', 'BE', ['Berlin']),
    ('Brandenburg', 'BB', ['Potsdam']),
    ('Bremen', 'HB', ['Bremen']),
    ('Hamburg', 'HH', ['Hamburg']),
    ('Hessen', 'HE', ['Frankfurt am Main']),
    ('Mecklenburg-Vorpommern', 'MV', ['Schwerin']),
    ('Niedersachsen', 'NI', ['Hannover']),
    ('Nordrhein-Westfalen', 'NW', ['Bonn', 'Köln']),
    ('Rheinland-Pfalz', 'RP', ['Mainz']),
    ('Saarland', 'SL', ['Saarbrücken']),
    ('Sachsen', 'SN', ['Dresden']),
    ('Sachsen-Anhalt', 'ST', ['Magdeburg']),
    ('Schleswig-Holstein', 'SH', ['Kiel']),
    ('Thüringen', 'TH', ['Erfurt']),
]

NAMES = [
    ('Alex', 'Weber'),
    ('Robin', 'Fischer'),
    ('Kim', 'Meyer'),
    ('Sam', 'Schmidt'),
    ('Mika', 'Wagner'),
    ('Luca', 'Becker'),
    ('Charlie', 'Hoffmann'),
    ('Jules', 'Koch'),
    ('Toni', 'Wolf'),
    ('Noah', 'Klein'),
    ('Lea', 'Schulz'),
    ('Chris', 'Braun'),
]

TYPES = ['apartment', 'studio', 'house', 'room']

AMENITIES = [
    'Wi-Fi',
    'Kitchen',
    'Parking',
    'Balcony',
    'Heating',
    'Washing machine',
]

REQUIRED_MODELS = (
    'Land',
    'City',
    'District',
    'Street',
    'Listing',
    'Features',
    'Booking',
    'Review',
    'ListingView',
    'SearchHistory',
)

COUNTS = {
    'Land': 16,
    'City': 18,
    'District': 36,
    'Street': 36,
    'User': 12,
    'Listing': 72,
    'Features': 48,
    'Booking': 74,
    'Review': 2,
}


def norm(value):
    return ''.join(
        c for c in str(value).casefold()
        if c.isalnum()
    )


def resolve():
    result = {'User': get_user_model()}
    installed = list(apps.get_models())

    for name in REQUIRED_MODELS:
        aliases = {norm(name)} | (
            {'feature'} if name == 'Features' else set()
        )

        matches = [
            m for m in installed
            if norm(m.__name__) in aliases and not m._meta.proxy
        ]

        if len(matches) != 1:
            raise CommandError(
                f'Expected one {name} model; '
                f'found {[m._meta.label for m in matches]}.'
            )

        result[name] = matches[0]

    return result


def choices_for(field):
    return [
        (v, label)
        for v, label in field.flatchoices
        if v not in ('', None)
    ]


def coerce(field, value):
    if value is None:
        return None

    if field.is_relation:
        if not isinstance(value, field.related_model):
            raise CommandError(
                f'{field.model._meta.label}.{field.name}: '
                f'incompatible relation.'
            )
        return value

    choices = choices_for(field)

    if choices:
        for value_choice, label in choices:
            if norm(value) in (norm(value_choice), norm(label)):
                return value_choice

        raise CommandError(
            f'{field.model._meta.label}.{field.name}: '
            f'{value!r} not in choices {choices!r}.'
        )

    if isinstance(value, models.Model):
        raise CommandError(
            f'{field.model._meta.label}.{field.name}: '
            f'unexpected model object.'
        )

    if isinstance(field, models.DateTimeField) and not hasattr(value, 'hour'):
        raise CommandError(
            f'{field.model._meta.label}.{field.name}: expected datetime.'
        )

    if (
        isinstance(field, models.DateField)
        and not isinstance(field, models.DateTimeField)
        and hasattr(value, 'date')
    ):
        value = value.date()

    return field.to_python(value)


def scalar_fields(model):
    return [
        f for f in model._meta.concrete_fields
        if not f.primary_key and not f.generated
    ]


def row(
    model,
    data,
    *,
    alias='default',
    password=None,
    timestamps=None,
    exclude=(),
):
    """Only supply understood fields. Never guess values for unknown mandatory fields."""

    fields = scalar_fields(model)
    supplied = {norm(k): v for k, v in data.items()}
    kwargs = {}

    for f in fields:
        key = norm(f.name)

        if (
            (password is not None and f.name == 'password')
            or getattr(f, 'auto_now', False)
            or getattr(f, 'auto_now_add', False)
        ):
            continue

        if key in supplied:
            val = supplied[key]

            if val is None and not f.null:
                if f.has_default() or f.blank:
                    continue

                raise CommandError(
                    f'{model._meta.label}.{f.name} cannot be NULL.'
                )

            kwargs[f.name] = coerce(f, val)

        elif not (
            f.has_default()
            or f.has_db_default()
            or f.null
            or f.blank
        ):
            raise CommandError(
                f'Unmapped required field: '
                f'{model._meta.label}.{f.name} '
                f'({f.get_internal_type()}). No data committed.'
            )

    obj = model(**kwargs)
    obj._state.db = alias

    if password is not None:
        obj.set_password(password)

    obj.full_clean(exclude=exclude)
    obj.save(using=alias, force_insert=True)

    if timestamps:
        updates = {
            f.name: coerce(f, timestamps[f.name])
            for f in fields
            if f.name in timestamps
        }

        if updates:
            model._base_manager.using(alias).filter(
                pk=obj.pk
            ).update(**updates)

            for key, value in updates.items():
                setattr(obj, key, value)

    return obj


def aliases(value, *keys):
    return dict.fromkeys(keys, value)


def rels(model, objects):
    """Populate unambiguous geographic foreign keys by their declared target model."""

    out = {}

    for f in scalar_fields(model):
        if f.is_relation:
            candidates = [
                obj for obj in objects
                if isinstance(obj, f.related_model)
            ]

            if len(candidates) == 1:
                out[f.name] = candidates[0]

    return out


def field(model, *names):
    for f in scalar_fields(model):
        if norm(f.name) in {norm(name) for name in names}:
            return f

    return None


def ensure_mysql(alias, model_map):
    conn = connections[alias]

    if conn.vendor != 'mysql' or getattr(
        conn, 'mysql_is_mariadb', False
    ):
        raise CommandError(
            'Configure Django to use MySQL (not SQLite or MariaDB).'
        )

    if not conn.features.supports_transactions:
        raise CommandError('Transactions are required.')

    executor = MigrationExecutor(conn)

    if executor.migration_plan(
        executor.loader.graph.leaf_nodes()
    ):
        raise CommandError(
            'Apply migrations first: python manage.py migrate'
        )

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT TABLE_NAME, ENGINE
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_TYPE = 'BASE TABLE'
            """
        )
        engines = dict(cursor.fetchall())

    if any(
        str(engine).lower() != 'innodb'
        for engine in engines.values()
    ):
        raise CommandError(
            'All database tables must use InnoDB for rollback safety.'
        )

    for model in model_map.values():
        if model._meta.db_table not in engines:
            raise CommandError(
                f'Missing table: {model._meta.db_table}'
            )

    return conn


def generate(m, password, seed, warn):
    rnd = random.Random(seed)

    now = timezone.now()
    today = (
        timezone.localdate(now)
        if timezone.is_aware(now)
        else now.date()
    )

    def make(name, data, **kwargs):
        return row(m[name], data, **kwargs)

    # Geography
    geography = []

    for land_name, code, cities in GEOGRAPHY:
        land = make(
            'Land',
            {
                **aliases(
                    land_name,
                    'name',
                    'title',
                    'land',
                    'state',
                    'land_name',
                ),
                **aliases(
                    code,
                    'code',
                    'abbreviation',
                    'short_name',
                    'iso_code',
                ),
            },
        )

        for city_name in cities:
            city = make(
                'City',
                {
                    **rels(m['City'], [land]),
                    **aliases(
                        city_name,
                        'name',
                        'title',
                        'city',
                        'city_name',
                    ),
                },
            )

            for j in range(2):
                district_name = f'{city_name} Demo {j + 1}'

                district = make(
                    'District',
                    {
                        **rels(m['District'], [land, city]),
                        **aliases(
                            district_name,
                            'name',
                            'title',
                            'district',
                            'district_name',
                        ),
                    },
                )

                street = make(
                    'Street',
                    {
                        **rels(m['Street'], [land, city, district]),
                        **aliases(
                            f'{city_name} Demo Street {j + 1}',
                            'name',
                            'title',
                            'street',
                            'street_name',
                        ),
                    },
                )

                geography.append(
                    (land, city, district, street, city_name)
                )

    # Groups
    tenant, created_t = Group.objects.get_or_create(name='Tenant')
    landlord, created_l = Group.objects.get_or_create(name='Landlord')

    if created_t or created_l:
        warn(
            'Role group(s) created without guessed permissions. '
            'Configure project-specific grants before permission tests.'
        )

    # Users
    users = []

    for i, (first, last) in enumerate(NAMES):
        username = (
            ['landlord', 'renter'][i]
            if i < 2
            else ('observer' if i == 11 else f'demo{i + 1:02d}')
        )

        email = username + '@example.test'

        data = {
            **aliases(username, 'username', 'login'),
            'email': email,
            'first_name': first,
            'last_name': last,
            'name': first + ' ' + last,
            'full_name': first + ' ' + last,
            'is_active': True,
            'is_staff': False,
            'is_superuser': False,
            'phone': f'+491520000{i:04d}',
            'phone_number': f'+491520000{i:04d}',
        }

        data[m['User'].USERNAME_FIELD] = (
            email
            if m['User'].USERNAME_FIELD == 'email'
            else username
        )

        # All users are tenants; first six are also listing owners.
        user = make('User', data, password=password)

        if not hasattr(user, 'groups'):
            raise CommandError(
                'User model has no groups relation.'
            )

        user.groups.add(tenant)

        if i < 6:
            user.groups.add(landlord)

        users.append(user)

    # Listings
    listings = []

    type_field = field(
        m['Listing'],
        'estate_type',
        'property_type',
        'listing_type',
        'type',
    )

    if not type_field:
        raise CommandError(
            'Cannot identify Listing estate_type field.'
        )

    available = choices_for(type_field)

    estate_types = (
        [value for value, label in available]
        if available
        else TYPES
    )

    if len(estate_types) < 4:
        warn(
            f'Only {len(estate_types)} estate choices in installed model.'
        )

    for i in range(72):
        land, city, district, street, city_name = geography[i % 36]

        title = f'{city_name} demo rental {i + 1:02d}'
        owner = users[i % 6]
        price = Decimal(45 + 5 * rnd.randrange(20))
        deleted = i == 71

        data = {
            **rels(m['Listing'], [land, city, district, street]),
            **aliases(owner, 'owner', 'landlord', 'host', 'user'),
            type_field.name: estate_types[i % len(estate_types)],
            'title': title,
            'name': title,
            'description': (
                f'Synthetic rental for functional testing in {city_name}.'
            ),
            **aliases(
                price,
                'price_per_night',
                'price',
                'nightly_price',
            ),
            'rooms': 2 + i % 3,
            'beds': 2 + i % 2,
            'bathrooms': 1,
            'max_guests': 4,
            'is_active': not deleted,
            'is_deleted': deleted,
            'deleted_at': (
                now - timedelta(days=1)
                if deleted
                else None
            ),
            **aliases(
                str(i % 40 + 1),
                'house_number',
                'building_number',
                'street_number',
            ),
            'address': f'{city_name} Demo Street {i % 2 + 1}',
        }

        listing = make(
            'Listing',
            data,
            timestamps={
                'created_at': now - timedelta(days=100 - i),
                'updated_at': (
                    now - timedelta(days=1)
                    if deleted
                    else now - timedelta(days=100 - i)
                ),
            },
        )

        listings.append((listing, owner, price))

    # Features
    for i in range(48):
        listing = listings[i % 48][0]
        label = AMENITIES[i % len(AMENITIES)]

        features_model = m['Features']

        data = {
            **rels(features_model, [listing]),
            **aliases(
                label,
                'name',
                'title',
                'feature',
                'feature_name',
                'amenity',
                'description',
            ),
        }

        feature_type = field(
            features_model,
            'feature_type',
            'type',
            'category',
        )

        if feature_type and choices_for(feature_type):
            data[feature_type.name] = choices_for(
                feature_type
            )[i % len(choices_for(feature_type))][0]

        # Boolean feature sets commonly use columns rather than a feature name.
        for j, f in enumerate(scalar_fields(features_model)):
            if (
                isinstance(f, models.BooleanField)
                and f.name not in data
            ):
                data[f.name] = ((i + j) % 3 != 0)

        make('Features', data)

    # Bookings
    booking_plan = [
        ('COMPLETED', 0, -30),
        ('COMPLETED', 0, -20),
        ('COMPLETED', 0, -10),
    ]

    booking_plan += [
        ('PENDING', i, 20 + i)
        for i in range(35)
    ]

    booking_plan += [
        ('CONFIRMED', i + 35, 80 + i)
        for i in range(34)
    ]

    booking_plan += [
        ('CANCELLED', 69, 140),
        ('REJECTED', 70, 145),
    ]

    completed = []

    for i, (status, listing_index, offset) in enumerate(booking_plan):
        listing, owner, price = listings[listing_index]
        renter = users[6 + i % 5]

        start = today + timedelta(days=offset)
        end = start + timedelta(days=2)

        created = (
            now + timedelta(days=offset - 5)
            if offset < 0
            else now - timedelta(days=3)
        )

        data = {
            **aliases(listing, 'listing', 'property'),
            **aliases(
                renter,
                'renter',
                'tenant',
                'guest',
                'user',
                'customer',
            ),
            'start_date': start,
            'end_date': end,
            'check_in': start,
            'check_out': end,
            'price_per_night': price,
            'total_price': price * 2,
            'status': status,
            **aliases(
                2,
                'guests_count',
                'guest_count',
                'guests',
                'number_of_guests',
            ),
            'rejection_reason': (
                'Synthetic rejection scenario'
                if status == 'REJECTED'
                else ''
            ),
            'cancelled_by': (
                renter if status == 'CANCELLED' else None
            ),
            'cancelled_at': (
                now - timedelta(days=1)
                if status == 'CANCELLED'
                else None
            ),
            'confirmed_at': (
                created + timedelta(hours=1)
                if status in ('CONFIRMED', 'COMPLETED')
                else None
            ),
            'completed_at': (
                now + timedelta(days=offset + 3)
                if status == 'COMPLETED'
                else None
            ),
        }

        booking = make(
            'Booking',
            data,
            timestamps={
                'created_at': created,
                'updated_at': now,
            },
            exclude=(
                ('start_date',)
                if status == 'COMPLETED'
                else ()
            ),
        )

        if status == 'COMPLETED':
            completed.append(
                (booking, listing, renter, owner)
            )

    # Reviews
    for i, rating in enumerate((1, 5)):
        booking, listing, user, owner = completed[i]

        comment = [
            'Synthetic critical review',
            'Synthetic positive review',
        ][i]

        make(
            'Review',
            {
                **aliases(booking, 'booking', 'reservation'),
                **aliases(listing, 'listing', 'property'),
                **aliases(
                    user,
                    'author',
                    'reviewer',
                    'renter',
                    'tenant',
                    'user',
                ),
                **aliases(
                    owner,
                    'landlord',
                    'owner',
                    'reviewee',
                ),
                **aliases(rating, 'rating', 'score', 'stars'),
                **aliases(
                    comment,
                    'comment',
                    'text',
                    'content',
                    'body',
                    'description',
                    'review',
                ),
            },
            timestamps={
                'created_at': now - timedelta(days=5 - i)
            },
        )

    # Listing views
    view_model = m['ListingView']
    count_field = field(
        view_model,
        'count',
        'views',
        'view_count',
        'views_count',
    )

    view_plan = (
        [(0, users[7], 2), (1, users[8], 1)]
        if count_field
        else [
            (0, users[7], 1),
            (0, None, 1),
            (1, users[8], 1),
        ]
    )

    for listing_index, user, count in view_plan:
        data = {
            **aliases(
                listings[listing_index][0],
                'listing',
                'property',
            ),
            **aliases(
                user,
                'user',
                'viewer',
                'visitor',
            ),
            'session_key': (
                f'demo-view-{listing_index}-{count}'
            ),
        }

        if count_field:
            data[count_field.name] = count

        make(
            'ListingView',
            data,
            timestamps={
                'created_at': now - timedelta(hours=listing_index + 1)
            },
        )

    # Search history
    search_model = m['SearchHistory']
    count_field = field(
        search_model,
        'count',
        'search_count',
        'searches_count',
        'frequency',
    )

    search_plan = (
        [('apartment', 2), ('studio', 1)]
        if count_field
        else [
            ('apartment', 1),
            ('apartment', 1),
            ('studio', 1),
        ]
    )

    for i, (query, count) in enumerate(search_plan):
        data = {
            **aliases(
                query,
                'query',
                'search_query',
                'search_term',
                'term',
                'keyword',
                'search_text',
                'text',
            ),
            **aliases(
                users[7 + i % 2],
                'user',
                'searcher',
                'tenant',
            ),
            'session_key': f'demo-search-{i}',
        }

        if count_field:
            data[count_field.name] = count

        make(
            'SearchHistory',
            data,
            timestamps={
                'created_at': now - timedelta(hours=i + 1)
            },
        )

    return dict(
        COUNTS,
        ListingView=len(view_plan),
        SearchHistory=len(search_plan),
    )


class Command(BaseCommand):
    help = (
        'Generate new synthetic demo data directly '
        'in an empty Rentplace MySQL database.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--inspect',
            action='store_true',
            help='Print model schema; no database writes.',
        )

        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Generate and validate, then roll back all rows.',
        )

        parser.add_argument(
            '--seed',
            type=int,
            default=42,
            help='Random seed for reproducible prices.',
        )

        parser.add_argument(
            '--confirm-demo',
            action='store_true',
            help='Confirm this is a dedicated demo database.',
        )

    def handle(self, *args, **options):
        model_map = resolve()

        if options['inspect']:
            for name, model in model_map.items():
                self.stdout.write(
                    f'{name}: {model._meta.label}'
                )

                for f in scalar_fields(model):
                    target = (
                        f' -> {f.related_model._meta.label}'
                        if f.is_relation
                        else ''
                    )

                    self.stdout.write(
                        f'  {f.name}: {f.get_internal_type()}'
                        f'{target}; null={f.null}; blank={f.blank}; '
                        f'choices={choices_for(f)}'
                    )

            return

        if not options['confirm_demo']:
            raise CommandError(
                'Use --confirm-demo only for an empty '
                'dedicated demonstration database.'
            )

        ensure_mysql('default', model_map)

        password = (
            os.environ.get('RENTPLACE_DEMO_PASSWORD')
            or getpass('Password for synthetic demo users: ')
        )

        if len(password) < 12:
            raise CommandError(
                'Choose a demo password of at least 12 characters.'
            )

        try:
            with transaction.atomic():
                occupied = [
                    name
                    for name, model in model_map.items()
                    if model._base_manager.exists()
                ]

                if occupied:
                    raise CommandError(
                        'Refusing to overwrite existing data: '
                        + ', '.join(occupied)
                        + '. Use an empty demo database.'
                    )

                expected = generate(
                    model_map,
                    password,
                    options['seed'],
                    self.stderr.write,
                )

                for name, count in expected.items():
                    actual = model_map[name]._base_manager.count()

                    if actual != count:
                        raise CommandError(
                            f'{name}: expected {count}, found {actual}.'
                        )

                    self.stdout.write(
                        f'{name}: {actual}'
                    )

                if options['dry_run']:
                    transaction.set_rollback(True)

        except ValidationError as exc:
            raise CommandError(
                f'Model validation failed; transaction rolled back: {exc}'
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                'Dry run passed; records rolled back.'
                if options['dry_run']
                else 'Generated new demo data in MySQL.'
            )
        )


if __name__ == '__main__':
    Command().run_from_argv([sys.argv[0], 'seed_db', *sys.argv[1:]])
