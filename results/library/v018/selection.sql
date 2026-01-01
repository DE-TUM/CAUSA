create table selected as
  select 'MSL' as library, 1 as pref, c.system_key
  from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/msl/catalog.parquet' c
  where c.endpoints_unresolved = 0                                   -- every endpoint resolved
    and (select count(*) from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/msl/roots.parquet' r              -- >= 2 shared roots ...
         where r.system_key = c.system_key and r.physical                  -- 3e5ed1fa: physical roots only (criteria as before)
           and r.consumers >= 2                                      -- ... each with >= 2 consumers
           and exists (select 1 from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/msl/uncertainty.parquet' u -- ... and an interval
                       where u.system_key = r.system_key and u.owner = r.owner
                         and u.owner_kind = r.owner_kind and u.name = r.name
                         and u.lower is not null and u.upper is not null)) >= 2
  union all
  select 'Buildings' as library, 2 as pref, c.system_key
  from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/buildings/catalog.parquet' c
  where c.endpoints_unresolved = 0                                   -- every endpoint resolved
    and (select count(*) from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/buildings/roots.parquet' r              -- >= 2 shared roots ...
         where r.system_key = c.system_key and r.physical                  -- 3e5ed1fa: physical roots only (criteria as before)
           and r.consumers >= 2                                      -- ... each with >= 2 consumers
           and exists (select 1 from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/buildings/uncertainty.parquet' u -- ... and an interval
                       where u.system_key = r.system_key and u.owner = r.owner
                         and u.owner_kind = r.owner_kind and u.name = r.name
                         and u.lower is not null and u.upper is not null)) >= 2
  union all
  select 'AixLib' as library, 3 as pref, c.system_key
  from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/aixlib/catalog.parquet' c
  where c.endpoints_unresolved = 0                                   -- every endpoint resolved
    and (select count(*) from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/aixlib/roots.parquet' r              -- >= 2 shared roots ...
         where r.system_key = c.system_key and r.physical                  -- 3e5ed1fa: physical roots only (criteria as before)
           and r.consumers >= 2                                      -- ... each with >= 2 consumers
           and exists (select 1 from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/aixlib/uncertainty.parquet' u -- ... and an interval
                       where u.system_key = r.system_key and u.owner = r.owner
                         and u.owner_kind = r.owner_kind and u.name = r.name
                         and u.lower is not null and u.upper is not null)) >= 2
  union all
  select 'IDEAS' as library, 4 as pref, c.system_key
  from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/ideas/catalog.parquet' c
  where c.endpoints_unresolved = 0                                   -- every endpoint resolved
    and (select count(*) from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/ideas/roots.parquet' r              -- >= 2 shared roots ...
         where r.system_key = c.system_key and r.physical                  -- 3e5ed1fa: physical roots only (criteria as before)
           and r.consumers >= 2                                      -- ... each with >= 2 consumers
           and exists (select 1 from '<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa/ideas/uncertainty.parquet' u -- ... and an interval
                       where u.system_key = r.system_key and u.owner = r.owner
                         and u.owner_kind = r.owner_kind and u.name = r.name
                         and u.lower is not null and u.upper is not null)) >= 2;
