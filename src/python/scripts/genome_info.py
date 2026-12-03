#!/usr/bin/env python
"""
Copyright [1999-2015] Wellcome Trust Sanger Institute and the EMBL-European Bioinformatics Institute
Copyright [2016-2025] EMBL-European Bioinformatics Institute

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

     http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""

import argparse
import json

from ensembl.production.metadata.api.factories.genomes import GenomeInputFilters, GenomeQueryBuilder
from ensembl.production.metadata.api.models import (
    Assembly,
    Dataset,
    DatasetSource,
    DatasetStatus,
    EnsemblRelease,
    Genome,
    GenomeDataset,
    OrganismGroup,
    ReleaseStatus,
)
from ensembl.utils.database import DBConnection


def genome_records(args, genome_id_key):
    columns = [
        Genome.genome_uuid.label(genome_id_key),
        Genome.production_name.label("species"),
        Assembly.assembly_default.label("assembly"),
        Assembly.ensembl_name.label("assembly_name"),
        Assembly.accession.label("assembly_accession"),
        Assembly.level.label("assembly_level"),
        OrganismGroup.name.label("division"),
        DatasetSource.name.label("database"),
        DatasetSource.type.label("database_type"),
    ]

    seen = set()
    with DBConnection(args.metadata_db_uri).session_scope() as session:
        for dataset_type in args.dataset_name:
            filters = GenomeInputFilters(
                metadata_db_uri=args.metadata_db_uri,
                genome_uuid=args.genome_uuid,
                species=args.species,
                division=args.organism_group,
                organism_group_type=args.organism_group_type,
                dataset_type=dataset_type,
                batch_size=0,
                columns=columns,
            )
            query = GenomeQueryBuilder(filters).build()
            if args.dataset_source:
                query = query.where(DatasetSource.name.in_(args.dataset_source))
            if args.unreleased_genomes:
                query = query.where(
                    EnsemblRelease.status != ReleaseStatus.RELEASED,
                    Dataset.status != DatasetStatus.RELEASED,
                )
            else:
                query = query.where(
                    EnsemblRelease.status == ReleaseStatus.RELEASED,
                    Dataset.status == DatasetStatus.RELEASED,
                )
            query = query.order_by(
                Genome.production_name,
                Genome.genome_uuid,
                EnsemblRelease.version.desc(),
                GenomeDataset.is_current.desc(),
                Dataset.dataset_id.desc(),
                OrganismGroup.name,
            )
            for record in session.execute(query).mappings():
                genome_uuid = record[genome_id_key]
                if genome_uuid not in seen:
                    seen.add(genome_uuid)
                    yield dict(record)


def main(*, genome_id_key="genome_id"):
    parser = argparse.ArgumentParser(description="Fetch Ensembl genome and dataset information")
    parser.add_argument("-g", "--genome_uuid", nargs="*", default=[])
    parser.add_argument("-s", "--species", "--species_name", nargs="*", default=[])
    parser.add_argument("-d", "--organism_group", nargs="*", default=[])
    parser.add_argument("-p", "--organism_group_type", default="Division")
    parser.add_argument("-u", "--unreleased_genomes", action="store_true", help="Fetch only unreleased genomes and datasets")
    parser.add_argument("-n", "--dataset_name", nargs="+", default=["assembly"], help="Dataset types in order of preference")
    parser.add_argument("-r", "--dataset_source", nargs="*", default=[])
    parser.add_argument("-m", "--metadata_db_uri", required=True)
    parser.add_argument("-t", "--taxonomy_db_uri", help="Accepted for compatibility with existing callers")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args()

    with open(args.output, "w", encoding="utf-8") as output:
        for record in genome_records(args, genome_id_key):
            output.write(json.dumps(record) + "\n")


if __name__ == "__main__":
    main()
