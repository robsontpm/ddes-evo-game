# ======================================================================================
#  The Lyapunov exponents PLOTS (what is plotted). The style is in lyap-style.gp.
#  Needs: datafile, outbase (set by the driver), and the style variables.
#  Data columns (see the header of the data file):
#    1: gamma, 2: status (1 = ok), 3..2+k: lambda_1..lambda_k, 3+k..2+2k: their errors
#  where k is the number of computed exponents (klyap, default 5).
# ======================================================================================
if (!exists("klyap")) klyap = 5
if (nlyap > klyap) nlyap = klyap

ok(c) = (column(2) == 1 ? column(c) : NaN)

if (use_bars) load barsfile

# 1) all plotted exponents, full range
set output outbase.'.'.ext
set autoscale y
plot for [i=1:nlyap] datafile using 1:(ok(2+i)) with @lyap_with ls i title lambda_title(i), \
     0 with lines ls 100 notitle

# 2) zoom around zero (to see the sign of the leading exponents)
set output outbase.'-zoom.'.ext
set yrange [zoom_ymin:zoom_ymax]
replot

# 3) the leading exponent with the error estimate (standard error from block averages)
set output outbase.'-lambda1.'.ext
set yrange [zoom_ymin:zoom_ymax]
plot datafile using 1:(ok(3)):(ok(3+klyap)) with yerrorbars ls 1 title lambda_title(1), \
     0 with lines ls 100 notitle

set output
