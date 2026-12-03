#!/usr/bin/env bash
set -euo pipefail

ensembl_branch=main
if [[ ${ENSEMBL_TARGET_BRANCH:-} =~ ^release/[0-9]+$ ]]; then
  ensembl_branch=$ENSEMBL_TARGET_BRANCH
fi

for repo in ensembl-test ensembl ensembl-io ensembl-compara ensembl-datacheck ensembl-variation ensembl-metadata ensembl-funcgen; do
  url="https://github.com/Ensembl/$repo.git"
  branch=main
  if [[ "$ensembl_branch" != main ]] && git ls-remote --exit-code --heads "$url" "refs/heads/$ensembl_branch" >/dev/null; then
    branch=$ensembl_branch
  fi
  git clone --depth 1 --branch "$branch" "$url"
done
git clone --depth 1 --branch version/2.7.0 https://github.com/Ensembl/ensembl-hive.git
git clone --depth 1 --branch main https://github.com/Ensembl/ensembl-orm.git
git clone --depth 1 --branch main https://github.com/Ensembl/ensembl-taxonomy.git

export PERL5LIB="$PWD/modules:$PWD/ensembl-datacheck/lib"
for repo in ensembl-test ensembl ensembl-io ensembl-compara ensembl-variation ensembl-metadata ensembl-funcgen ensembl-hive ensembl-orm ensembl-taxonomy; do
  PERL5LIB="$PERL5LIB:$PWD/$repo/modules"
done

cpanm --sudo --installdeps --with-recommends --notest --cpanfile ensembl/cpanfile .
cpanm --sudo --installdeps --notest --cpanfile ensembl-hive/cpanfile .
cpanm --sudo --installdeps --notest --cpanfile ensembl-datacheck/cpanfile .
cpanm --sudo --notest .github/ci/kyotocabinet-perl-1.20.tar.gz
cpanm --sudo --installdeps --notest .

{
  echo "PERL5LIB=$PERL5LIB"
  echo "TEST_AUTHOR=$USER"
} >> "$GITHUB_ENV"
