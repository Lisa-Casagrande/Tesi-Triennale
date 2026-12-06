# Configurazione di compilazione: `latexmk` dalla root del repository.
$ENV{'TZ'} = 'Europe/Rome';

# pdfLaTeX con shell-escape (richiesto dal pacchetto minted)
$pdf_mode = 1;
$pdflatex = 'pdflatex -shell-escape -synctex=1 -interaction=nonstopmode -file-line-error %O %S';

# Glossario (pacchetto glossaries): esegue makeglossaries quando serve
add_cus_dep('glo', 'gls', 0, 'run_makeglossaries');
add_cus_dep('acn', 'acr', 0, 'run_makeglossaries');
sub run_makeglossaries {
    my ($base_name, $path) = fileparse($_[0]);
    pushd($path);
    my $return = system "makeglossaries", $base_name;
    popd();
    return $return;
}
push @generated_exts, 'glo', 'gls', 'glg', 'acn', 'acr', 'alg', 'ist';
$clean_ext .= ' %R.ist %R.xdy';
