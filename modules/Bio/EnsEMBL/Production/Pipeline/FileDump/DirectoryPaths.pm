=head1 LICENSE

Copyright [1999-2015] Wellcome Trust Sanger Institute and the EMBL-European Bioinformatics Institute
Copyright [2016-2026] EMBL-European Bioinformatics Institute

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

     http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.

=cut

package Bio::EnsEMBL::Production::Pipeline::FileDump::DirectoryPaths;

use strict;
use warnings;
use base ('Bio::EnsEMBL::Production::Pipeline::FileDump::Base');
use Bio::EnsEMBL::DBSQL::DBAdaptor;
use Bio::EnsEMBL::Utils::URI qw/parse_uri/;

use File::Spec::Functions qw/catdir/;
use Path::Tiny;

sub run {
  my ($self) = @_;
  my $analysis_types = $self->param_required('analysis_types');
  my $data_category  = $self->param_required('data_category');

  if (scalar(@$analysis_types) == 0) {
    $self->complete_early("No $data_category analyses specified");
  }

  my $dba = $self->dba;
  $self->param('species_name', $self->species_name($dba));
  $self->param('annotation_source', $self->annotation_source($dba));
  $self->param('assembly', $self->assembly($dba));
  if ($data_category =~ /geneset|variation|homology/) {
    $self->param('geneset', $self->geneset($dba));
  }

  my ($output_dir, $web_dir, $ftp_dir) =
    $self->directories($data_category);

  $self->param('output_dir', $output_dir);
  $self->param('web_dir', $web_dir);
  $self->param('ftp_dir', $ftp_dir);

}

sub write_output {
  my ($self) = @_;

  my $data_category = $self->param_required('data_category');

  my %output = (
    data_category   => $data_category,
    species_name    => $self->param('species_name'),
    assembly        => $self->param('assembly'),
    output_dir      => $self->param('output_dir'),
    web_dir         => $self->param('web_dir'),
    ftp_dir         => $self->param('ftp_dir'),
    annotation_source => $self->param_required('annotation_source')
  );
  if ($data_category =~ /geneset|variation|homology/) {
    $output{'geneset'} = $self->param('geneset');
  }

  $self->dataflow_output_id(\%output, 3);
}

sub directories {
  my ($self, $data_category) = @_;

  my $dump_dir    = $self->param_required('dump_dir');
  my $web_dirname = $self->param_required('web_dirname');
  my $assembly    = $self->param('assembly');

  my $subdirs;
  my @data_categories = ("genome", "geneset", "rnaseq", "variation", "homology", "stats");
  if ( grep { $_ eq $data_category } @data_categories ) {
    $subdirs = catdir(
      $self->assembly_subdirs($assembly),
      $self->param_required('annotation_source'),
      $self->geneset_date(),
      $self->param_required("${data_category}_dirname"),
    );

    if ($data_category eq "homology") {
      $subdirs = catdir($subdirs, $self->homology_release_label($assembly));
    }
  }

  my $output_dir = catdir(
    $dump_dir,
    $subdirs
  );

  my $web_dir = catdir(
    $dump_dir,
    $web_dirname
  );

  my $ftp_dir;
  if ($self->param_is_defined('ftp_root')) {
    $ftp_dir = catdir(
      $self->param('ftp_root'),
      $subdirs
    );
  }

  return ($output_dir, $web_dir, $ftp_dir);
}

# Split an INSDC assembly accession into a hashed directory path,
# e.g. GCA_000001405.29 => (GCA, 000, 001, 405, 29)
sub assembly_subdirs {
  my ($self, $assembly) = @_;

  if (!defined $assembly || $assembly !~ /^(GC[AF])_(\d+)\.(\d+)$/) {
    $self->throw(
      "Cannot build directory path from assembly accession '" .
      ($assembly // 'undef') . "': expected format GCA_NNNNNNNNN.V"
    );
  }
  my ($prefix, $digits, $version) = ($1, $2, $3);

  return ($prefix, unpack('(A3)*', $digits), $version);
}

# Geneset date (YYYY_MM) used in the directory path. It is mandatory for
# categories that carry a geneset; others fall back to 'no_date'.
sub geneset_date {
  my ($self) = @_;

  return $self->param('geneset') if $self->param_is_defined('geneset');

  my $mca = $self->dba->get_adaptor('MetaContainer');
  my $geneset = $mca->single_value_by_key('genebuild.last_geneset_update');
  if (!defined $geneset || $geneset eq '') {
    $self->warning("No genebuild.last_geneset_update in core db; using 'no_date'");
    return 'no_date';
  }
  $geneset =~ s/[\-\s]/_/g;

  return $geneset;
}

# Label of the most recent released partial release containing this
# assembly, taken from the genome metadata db.
sub homology_release_label {
  my ($self, $assembly) = @_;

  my $uri = parse_uri($self->param_required('metadata_db_uri'));
  my $metadata_dba = Bio::EnsEMBL::DBSQL::DBAdaptor->new(
    -host   => $uri->host,
    -port   => $uri->port,
    -user   => $uri->user,
    -pass   => $uri->pass,
    -dbname => $uri->db_params->{dbname},
  );

  my $sql = q/
    SELECT er.label
    FROM genome g
      JOIN genome_release gr ON g.genome_id = gr.genome_id
      JOIN assembly a ON g.assembly_id = a.assembly_id
      JOIN ensembl_release er ON gr.release_id = er.release_id
    WHERE a.accession = ?
      AND er.status = 'Released'
      AND er.release_type = 'partial'
    ORDER BY er.release_date DESC, er.version DESC
    LIMIT 1
  /;
  my $labels = $metadata_dba->dbc->sql_helper->execute_simple(
    -SQL    => $sql,
    -PARAMS => [ $assembly ],
  );
  $metadata_dba->dbc->disconnect_if_idle;

  if (!scalar(@$labels)) {
    $self->throw("No released partial release found in metadata db for assembly $assembly");
  }
  my $label = $labels->[0];
  $label =~ s/\-/_/g;

  return $label;
}

1;
