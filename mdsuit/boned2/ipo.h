// ipo.h

#ifndef __ipo
#define __ipo

void CalcIpo( model_t *md, keypool_t *kp, char *frame_name, coordsys_t *cs, fp_t ipo_time );
curve_points_t * CalcIpoCurve( vec2d_t p1, vec2d_t p2, ipoChar c1, ipoChar c2, int pointnum );
void CalcIpoCurvePoint( vec2d_t p1, vec2d_t p2, ipoChar c1, ipoChar c2, fp_t ipo_time, vec2d_t res );

#endif
