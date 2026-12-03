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

from ensembl.production.hive.BaseProdRunnable import BaseProdRunnable
from ensembl.production.metadata.updater.core import CoreMetaUpdater


class MetadataUpdaterHiveCore(BaseProdRunnable):

    def run(self):
        database_uri = self.param_required("database_uri")
        metadata_uri = self.param_required("genome_metadata_uri")
        updater = CoreMetaUpdater(
            db_uri=database_uri,
            metadata_uri=metadata_uri,
            taxonomy_uri=self.param_required("taxonomy_uri"),
            release=self.param("release") if self.param_is_defined("release") else None,
        )
        updater.process_core()
        self.write_result({
            "metadata_uri": metadata_uri,
            "database_uri": database_uri,
            "email": self.param("email") if self.param_is_defined("email") else None,
        })
