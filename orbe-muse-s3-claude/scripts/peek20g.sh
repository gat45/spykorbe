f=/home/videl/spykorbe-s3/idf/docs/en/api-guides/coexist.rst
sed -n 40,70p $f; sed -n 180,195p $f; sed -n 205,262p $f | grep -v "^\s*$" | head -40
