#  See the NOTICE file distributed with this work for additional information
#  regarding copyright ownership.
#  Licensed under the Apache License, Version 2.0 (the "License");
#  you may not use this file except in compliance with the License.
#  You may obtain a copy of the License at
#      http://www.apache.org/licenses/LICENSE-2.0
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS,
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#  See the License for the specific language governing permissions and
#  limitations under the License.

import json
import os

from eHive import ParamException
from sqlalchemy.engine import make_url

from ensembl.production.hive.BaseProdRunnable import BaseProdRunnable


class MetadataUpdaterHiveProcessDb(BaseProdRunnable):
    def fetch_input(self):
        try:
            handover = json.loads(self.param_required("payload"))["input"]
        except (json.JSONDecodeError, KeyError, TypeError):
            raise ParamException("Expected a JSON handover payload with an input object") from None
        if not isinstance(handover, dict):
            raise ParamException("Expected a JSON handover payload with an input object")

        for name in ("comment", "database_uri", "email", "release", "source", "taxonomy_uri", "timestamp"):
            if name in handover:
                self.param(name, handover[name])

        if not self.param_is_defined("genome_metadata_uri"):
            if "metadata_uri" in handover:
                self.param("genome_metadata_uri", handover["metadata_uri"])
            elif self.param_is_defined("metadata_uri"):
                self.param("genome_metadata_uri", self.param("metadata_uri"))

    def run(self):
        database_uri = self.param_required("database_uri")
        database_name = make_url(database_uri).database
        if not database_name or "_core_" not in database_name:
            raise ParamException("Metadata handover requires an Ensembl core database")

        taxonomy_uri = (
            self.param("taxonomy_uri")
            if self.param_is_defined("taxonomy_uri")
            else os.environ.get("DEFAULT_TAXONOMY_URL")
        )
        if not taxonomy_uri:
            raise ParamException("Configure taxonomy_uri or DEFAULT_TAXONOMY_URL for core metadata handover")

        output = {
            "database_uri": database_uri,
            "genome_metadata_uri": self.param_required("genome_metadata_uri"),
            "taxonomy_uri": taxonomy_uri,
        }
        if self.param_is_defined("email"):
            output["email"] = self.param("email")
        if self.param_is_defined("release"):
            output["release"] = self.param("release")
        self.dataflow(output, 3)
