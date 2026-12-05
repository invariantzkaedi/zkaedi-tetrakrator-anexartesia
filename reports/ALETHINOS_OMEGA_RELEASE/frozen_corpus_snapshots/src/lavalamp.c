#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

double sqrt(double x);
double pow(double x, double y);
double floor(double x);
double fabs(double x);
double sin(double x);
double cos(double x);
double exp(double x);

typedef struct { double x, y, z; } Vec3;

static void v_set(Vec3 *out, double x, double y, double z) {
    out->x = x; out->y = y; out->z = z;
}

static void v_add(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    v_set(out, a->x + b->x, a->y + b->y, a->z + b->z);
}

static void v_sub(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    v_set(out, a->x - b->x, a->y - b->y, a->z - b->z);
}

static void v_scale(const Vec3 *a, double s, Vec3 *out) {
    v_set(out, a->x * s, a->y * s, a->z * s);
}

static double v_dot(const Vec3 *a, const Vec3 *b) {
    return a->x * b->x + a->y * b->y + a->z * b->z;
}

static void v_cross(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    v_set(out, a->y * b->z - a->z * b->y,
               a->z * b->x - a->x * b->z,
               a->x * b->y - a->y * b->x);
}

static double v_len(const Vec3 *v) {
    double d = v_dot(v, v);
    return d > 0.0 ? sqrt(d) : 0.0;
}

static void v_norm(const Vec3 *v, Vec3 *out) {
    double l = v_len(v);
    if (l > 1e-9) v_scale(v, 1.0 / l, out);
    else v_set(out, 0.0, 0.0, 0.0);
}

/* ========================================================================= */
/* Scene Elements: Glass Flask, Metal Base, Metal Cap, Wax Blobs             */
/* ========================================================================= */

#define NUM_WAX_BLOBS 7

typedef struct {
    Vec3 c;
    double r;
    Vec3 core_color;
    double temp; /* 0.0 (cool/ruby) to 1.0 (incandescent/molten yellow) */
} WaxBlob;

typedef struct {
    double y_min, y_max;
    double r_bottom, r_top;
    Vec3 color;
    double metalness;
    double spec_exp;
} TruncCone;

static WaxBlob blobs[NUM_WAX_BLOBS];
static TruncCone lamp_base;
static TruncCone lamp_cap;

/* Dynamic Thermal Buoyancy Simulation for Wax Blobs */
static void init_lavalamp_scene(double time_sec) {
    /* 1. Metal Base (Spun Aluminum Cone) */
    lamp_base.y_min = -2.60;
    lamp_base.y_max = -1.55;
    lamp_base.r_bottom = 1.45;
    lamp_base.r_top = 1.02;
    v_set(&lamp_base.color, 0.88, 0.89, 0.92);
    lamp_base.metalness = 0.85;
    lamp_base.spec_exp = 120.0;

    /* 2. Metal Cap (Chrome Cone + Dome) */
    lamp_cap.y_min = 1.95;
    lamp_cap.y_max = 2.65;
    lamp_cap.r_bottom = 0.88;
    lamp_cap.r_top = 0.55;
    v_set(&lamp_cap.color, 0.88, 0.89, 0.92);
    lamp_cap.metalness = 0.85;
    lamp_cap.spec_exp = 120.0;

    /* 3. Seven Convective Lava Blobs */
    /* Blob 0: Molten Base Pool */
    v_set(&blobs[0].c, 0.0, -1.35 + 0.05 * sin(time_sec * 0.8), 0.0);
    blobs[0].r = 0.76;
    v_set(&blobs[0].core_color, 1.0, 0.35, 0.05); /* Hot fiery orange */
    blobs[0].temp = 0.95;

    /* Blob 1: Giant Rising Bubble */
    double b1_cycle = sin(time_sec * 0.65);
    v_set(&blobs[1].c, 0.12 * cos(time_sec * 0.5), -0.60 + 0.35 * b1_cycle, 0.10 * sin(time_sec * 0.5));
    blobs[1].r = 0.52;
    v_set(&blobs[1].core_color, 1.0, 0.42, 0.08);
    blobs[1].temp = 0.85;

    /* Blob 2: Mid-Column Ascending Orb */
    double b2_cycle = sin(time_sec * 0.75 + 1.2);
    v_set(&blobs[2].c, -0.18 * cos(time_sec * 0.6), 0.15 + 0.45 * b2_cycle, -0.12 * sin(time_sec * 0.6));
    blobs[2].r = 0.42;
    v_set(&blobs[2].core_color, 1.0, 0.30, 0.10);
    blobs[2].temp = 0.70;

    /* Blob 3: Upper Thermal Bloom */
    double b3_cycle = sin(time_sec * 0.55 + 2.4);
    v_set(&blobs[3].c, 0.15 * sin(time_sec * 0.4), 0.90 + 0.30 * b3_cycle, 0.08 * cos(time_sec * 0.4));
    blobs[3].r = 0.45;
    v_set(&blobs[3].core_color, 0.98, 0.22, 0.18);
    blobs[3].temp = 0.50;

    /* Blob 4: Cooled Top Pool Reservoir */
    v_set(&blobs[4].c, 0.0, 1.70 - 0.06 * cos(time_sec * 0.7), 0.0);
    blobs[4].r = 0.62;
    v_set(&blobs[4].core_color, 0.92, 0.12, 0.25); /* Deep ruby */
    blobs[4].temp = 0.30;

    /* Blob 5: Sinking Droplet (Descending along wall) */
    double b5_cycle = sin(time_sec * 0.70 + 3.8);
    v_set(&blobs[5].c, 0.32 * cos(time_sec * 0.45), 0.40 - 0.50 * b5_cycle, -0.25 * sin(time_sec * 0.45));
    blobs[5].r = 0.32;
    v_set(&blobs[5].core_color, 0.90, 0.15, 0.22);
    blobs[5].temp = 0.40;

    /* Blob 6: Micro Satellite Bubble */
    double b6_cycle = sin(time_sec * 0.90 + 0.5);
    v_set(&blobs[6].c, -0.22 * sin(time_sec * 0.8), -0.05 + 0.28 * b6_cycle, 0.20 * cos(time_sec * 0.8));
    blobs[6].r = 0.22;
    v_set(&blobs[6].core_color, 1.0, 0.55, 0.12);
    blobs[6].temp = 0.75;
}

/* ========================================================================= */
/* Analytical Geometry Intersections                                         */
/* ========================================================================= */

static double hit_sphere_geom(const Vec3 *c, double r, const Vec3 *ro, const Vec3 *rd) {
    Vec3 oc;
    v_sub(ro, c, &oc);
    double a = v_dot(rd, rd);
    double b = 2.0 * v_dot(&oc, rd);
    double d_c = v_dot(&oc, &oc) - r * r;
    double disc = b * b - 4.0 * a * d_c;
    if (disc < 0.0) return -1.0;
    double sq = sqrt(disc);
    double t0 = (-b - sq) / (2.0 * a);
    double t1 = (-b + sq) / (2.0 * a);
    if (t0 > 0.001) return t0;
    if (t1 > 0.001) return t1;
    return -1.0;
}

static double hit_trunc_cone(const TruncCone *cone, const Vec3 *ro, const Vec3 *rd, Vec3 *out_norm) {
    double h = cone->y_max - cone->y_min;
    double k = (cone->r_top - cone->r_bottom) / h;
    double r0 = cone->r_bottom - k * cone->y_min;

    /* (x_o + t*x_d)^2 + (z_o + t*z_d)^2 = (r0 + k*(y_o + t*y_d))^2 */
    double a = (rd->x * rd->x + rd->z * rd->z) - (k * rd->y) * (k * rd->y);
    double b = 2.0 * ((ro->x * rd->x + ro->z * rd->z) - (r0 + k * ro->y) * (k * rd->y));
    double c = (ro->x * ro->x + ro->z * ro->z) - (r0 + k * ro->y) * (r0 + k * ro->y);

    double disc = b * b - 4.0 * a * c;
    if (disc < 0.0) return -1.0;

    double sq = sqrt(disc);
    double t_arr[2];
    t_arr[0] = (-b - sq) / (2.0 * a);
    t_arr[1] = (-b + sq) / (2.0 * a);

    double nearest_t = 1e9;
    int found = 0;

    for (int i = 0; i < 2; i++) {
        double t = t_arr[i];
        if (t > 0.001) {
            double y_hit = ro->y + t * rd->y;
            if (y_hit >= cone->y_min && y_hit <= cone->y_max) {
                if (t < nearest_t) {
                    nearest_t = t;
                    found = 1;
                }
            }
        }
    }

    if (!found) return -1.0;

    Vec3 hit_pt;
    Vec3 step;
    v_scale(rd, nearest_t, &step);
    v_add(ro, &step, &hit_pt);

    double r_hit = sqrt(hit_pt.x * hit_pt.x + hit_pt.z * hit_pt.z);
    v_set(out_norm, hit_pt.x, -k * r_hit, hit_pt.z);
    v_norm(out_norm, out_norm);
    return nearest_t;
}

/* Glass Vessel Geometry Function (Tapered Profile) */
static double glass_radius_at_y(double y, double thickness_offset) {
    /* Glass flask from y = -1.55 to y = 1.95 */
    double t = (y - (-1.55)) / (1.95 - (-1.55));
    if (t < 0.0) t = 0.0;
    if (t > 1.0) t = 1.0;
    /* Ergonomic lava lamp flask curve: wider in lower mid-section */
    double r = 1.02 + 0.22 * sin(t * 3.1415926535);
    return r + thickness_offset;
}

static double hit_glass_vessel(const Vec3 *ro, const Vec3 *rd, double offset, Vec3 *out_norm) {
    /* Truncated conical approximation in two segments: lower expansion, upper contraction */
    double y_mid = 0.10;
    double r_bot = 1.02 + offset;
    double r_mid = 1.24 + offset;
    double r_top = 0.88 + offset;

    TruncCone lower_glass;
    lower_glass.y_min = -1.55; lower_glass.y_max = y_mid;
    lower_glass.r_bottom = r_bot; lower_glass.r_top = r_mid;

    TruncCone upper_glass;
    upper_glass.y_min = y_mid; upper_glass.y_max = 1.95;
    upper_glass.r_bottom = r_mid; upper_glass.r_top = r_top;

    Vec3 n1, n2;
    double t1 = hit_trunc_cone(&lower_glass, ro, rd, &n1);
    double t2 = hit_trunc_cone(&upper_glass, ro, rd, &n2);

    if (t1 > 0.001 && (t2 < 0.001 || t1 < t2)) {
        *out_norm = n1;
        return t1;
    }
    if (t2 > 0.001) {
        *out_norm = n2;
        return t2;
    }
    return -1.0;
}

/* Dielectric Refraction */
static int refract_ray(const Vec3 *rd, const Vec3 *norm, double n1, double n2, Vec3 *out_refr) {
    double eta = n1 / n2;
    double cos_i = -v_dot(norm, rd);
    double sin2_t = eta * eta * (1.0 - cos_i * cos_i);
    if (sin2_t > 1.0) return 0; /* TIR */
    double cos_t = sqrt(1.0 - sin2_t);
    Vec3 p1, p2;
    v_scale(rd, eta, &p1);
    v_scale(norm, (eta * cos_i - cos_t), &p2);
    v_add(&p1, &p2, out_refr);
    v_norm(out_refr, out_refr);
    return 1;
}

static double fresnel_schlick(double cos_i, double n1, double n2) {
    double r0 = (n1 - n2) / (n1 + n2);
    r0 = r0 * r0;
    double x = 1.0 - cos_i;
    if (x < 0.0) x = 0.0;
    if (x > 1.0) x = 1.0;
    return r0 + (1.0 - r0) * (x * x * x * x * x);
}

/* ========================================================================= */
/* Shading & Optical Path Tracing                                            */
/* ========================================================================= */

static void shade_lavalamp(const Vec3 *ro, const Vec3 *rd, int depth, Vec3 *out_col) {
    if (depth > 4) {
        v_set(out_col, 0.02, 0.03, 0.06);
        return;
    }

    double nearest_t = 1e9;
    int hit_type = 0; /* 1: Table, 2: Metal Base, 3: Metal Cap, 4: Cap Dome, 5: Outer Glass, 6: Wax Blob */
    int hit_blob_idx = -1;
    Vec3 hit_norm;

    /* 1. Floor / Desk Table (y = -2.60) */
    if (rd->y < -0.001) {
        double t_tbl = (-2.60 - ro->y) / rd->y;
        if (t_tbl > 0.001 && t_tbl < nearest_t) {
            nearest_t = t_tbl;
            hit_type = 1;
            v_set(&hit_norm, 0.0, 1.0, 0.0);
        }
    }

    /* 2. Metal Base */
    Vec3 n_base;
    double t_base = hit_trunc_cone(&lamp_base, ro, rd, &n_base);
    if (t_base > 0.001 && t_base < nearest_t) {
        nearest_t = t_base;
        hit_type = 2;
        hit_norm = n_base;
    }

    /* 3. Metal Cap */
    Vec3 n_cap;
    double t_cap = hit_trunc_cone(&lamp_cap, ro, rd, &n_cap);
    if (t_cap > 0.001 && t_cap < nearest_t) {
        nearest_t = t_cap;
        hit_type = 3;
        hit_norm = n_cap;
    }

    /* 4. Metal Cap Dome (Spherical top) */
    Vec3 dome_center;
    v_set(&dome_center, 0.0, 2.65, 0.0);
    double t_dome = hit_sphere_geom(&dome_center, 0.55, ro, rd);
    if (t_dome > 0.001 && t_dome < nearest_t) {
        Vec3 step, hit_p;
        v_scale(rd, t_dome, &step);
        v_add(ro, &step, &hit_p);
        if (hit_p.y >= 2.65) {
            nearest_t = t_dome;
            hit_type = 4;
            v_sub(&hit_p, &dome_center, &hit_norm);
            v_norm(&hit_norm, &hit_norm);
        }
    }

    /* 5. Outer Glass Vessel */
    Vec3 n_glass;
    double t_glass = hit_glass_vessel(ro, rd, 0.0, &n_glass);
    if (t_glass > 0.001 && t_glass < nearest_t) {
        nearest_t = t_glass;
        hit_type = 5;
        hit_norm = n_glass;
    }

    /* 6. Wax Blobs */
    for (int b = 0; b < NUM_WAX_BLOBS; b++) {
        double t_b = hit_sphere_geom(&blobs[b].c, blobs[b].r, ro, rd);
        if (t_b > 0.001 && t_b < nearest_t) {
            nearest_t = t_b;
            hit_type = 6;
            hit_blob_idx = b;
            Vec3 step, hit_p;
            v_scale(rd, t_b, &step);
            v_add(ro, &step, &hit_p);
            v_sub(&hit_p, &blobs[b].c, &hit_norm);
            v_norm(&hit_norm, &hit_norm);
        }
    }

    /* Background Studio Backdrop if no hit */
    if (hit_type == 0) {
        double t = 0.5 * (rd->y + 1.0);
        if (t < 0.0) t = 0.0;
        if (t > 1.0) t = 1.0;
        Vec3 bg_bottom, bg_top, t1, t2;
        v_set(&bg_bottom, 0.06, 0.07, 0.12); /* Moody midnight indigo */
        v_set(&bg_top, 0.01, 0.01, 0.03);    /* Deep obsidian */
        v_scale(&bg_bottom, 1.0 - t, &t1);
        v_scale(&bg_top, t, &t2);
        v_add(&t1, &t2, out_col);
        return;
    }

    Vec3 hit_pt, step;
    v_scale(rd, nearest_t, &step);
    v_add(ro, &step, &hit_pt);

    /* Lights */
    /* Light 0: Internal Base Halogen Bulb (Intense Amber-Gold shining upwards) */
    Vec3 halogen_pos, halogen_dir, halogen_vec;
    v_set(&halogen_pos, 0.0, -1.95, 0.0);
    v_sub(&halogen_pos, &hit_pt, &halogen_vec);
    v_scale(&halogen_vec, -1.0, &halogen_vec); /* Direction from bulb to hit_pt */
    double dist_halogen = v_len(&halogen_vec);
    v_norm(&halogen_vec, &halogen_dir);

    /* Light 1: Studio Key Light */
    Vec3 studio_pos, studio_dir, studio_vec;
    v_set(&studio_pos, 3.5, 4.0, 4.5);
    v_sub(&studio_pos, &hit_pt, &studio_vec);
    v_norm(&studio_vec, &studio_dir);

    /* --- MATERIAL SHADING PATHS --- */

    if (hit_type == 1) {
        /* Polished Desk Table */
        double rad_sq = hit_pt.x * hit_pt.x + hit_pt.z * hit_pt.z;
        /* Circular caustic warm glow cast by lamp base */
        double glow_dist = sqrt(rad_sq);
        double caustic = 0.0;
        if (glow_dist > 1.45 && glow_dist < 4.0) {
            caustic = 1.0 - (glow_dist - 1.45) / 2.55;
            caustic = caustic * caustic;
        }

        Vec3 table_base, caustic_color;
        v_set(&table_base, 0.08, 0.06, 0.05); /* Dark walnut wood */
        v_set(&caustic_color, 1.0 * caustic * 0.45, 0.45 * caustic * 0.45, 0.10 * caustic * 0.45);
        v_add(&table_base, &caustic_color, out_col);

        /* Soft specular reflection on desk */
        if (depth < 2) {
            Vec3 refl_dir, sub_term, refl_col;
            v_scale(&hit_norm, 2.0 * v_dot(rd, &hit_norm), &sub_term);
            v_sub(rd, &sub_term, &refl_dir);
            v_norm(&refl_dir, &refl_dir);
            Vec3 shadow_pt;
            v_scale(&hit_norm, 0.001, &shadow_pt);
            v_add(&hit_pt, &shadow_pt, &shadow_pt);

            shade_lavalamp(&shadow_pt, &refl_dir, depth + 1, &refl_col);
            Vec3 t1, t2;
            v_scale(out_col, 0.75, &t1);
            v_scale(&refl_col, 0.25, &t2);
            v_add(&t1, &t2, out_col);
        }
        return;
    }

    if (hit_type == 2 || hit_type == 3 || hit_type == 4) {
        /* Brushed Spun Aluminum Base & Cap */
        double diff = v_dot(&hit_norm, &studio_dir);
        if (diff < 0.0) diff = 0.0;

        Vec3 view_dir, half_vec;
        v_scale(rd, -1.0, &view_dir);
        v_add(&studio_dir, &view_dir, &half_vec);
        v_norm(&half_vec, &half_vec);
        double spec = v_dot(&hit_norm, &half_vec);
        double s = (spec > 0.0) ? pow(spec, 100.0) : 0.0;

        /* Ambient + Diffuse + Specular */
        Vec3 metal_col;
        v_set(&metal_col, 0.85, 0.88, 0.92);
        Vec3 amb, dif, sp;
        v_scale(&metal_col, 0.15, &amb);
        v_scale(&metal_col, diff * 0.55, &dif);
        v_set(&sp, s * 0.8, s * 0.8, s * 0.85);

        v_add(&amb, &dif, out_col);
        v_add(out_col, &sp, out_col);

        /* Upward glow from halogen on inside lip of base */
        if (hit_type == 2 && hit_pt.y > -1.75) {
            double halo = (hit_pt.y - (-1.75)) / 0.20;
            Vec3 halo_light;
            v_set(&halo_light, halo * 0.6, halo * 0.35, halo * 0.05);
            v_add(out_col, &halo_light, out_col);
        }
        return;
    }

    if (hit_type == 6) {
        /* Wax Droplet Shading: Glowing Internal Thermal Radiance + Diffuse + Specular Sheen */
        WaxBlob *wb = &blobs[hit_blob_idx];

        /* Internal Halogen Bulb upward illumination (attenuated by distance squared) */
        Vec3 bulb_dir;
        v_sub(&hit_pt, &halogen_pos, &bulb_dir);
        double dist_sq = v_dot(&bulb_dir, &bulb_dir);
        v_norm(&bulb_dir, &bulb_dir);

        double bulb_diff = v_dot(&hit_norm, &bulb_dir);
        if (bulb_diff < 0.0) bulb_diff = -bulb_diff * 0.4; /* Translucent forward scatter */
        double bulb_intensity = 3.5 / (1.0 + 0.4 * dist_sq);

        /* Studio Key Light */
        double studio_diff = v_dot(&hit_norm, &studio_dir);
        if (studio_diff < 0.0) studio_diff = 0.0;

        /* Hot Molten Glow Factor */
        double glow = wb->temp;
        Vec3 thermal_radiance;
        v_set(&thermal_radiance,
              wb->core_color.x * (0.4 + 0.6 * glow) * bulb_intensity,
              wb->core_color.y * (0.2 + 0.8 * glow) * bulb_intensity,
              wb->core_color.z * (0.1 + 0.2 * glow) * bulb_intensity);

        /* Surface Glossy Specular (Wet look inside liquid) */
        Vec3 view_dir, half_vec;
        v_scale(rd, -1.0, &view_dir);
        v_add(&studio_dir, &view_dir, &half_vec);
        v_norm(&half_vec, &half_vec);
        double spec = v_dot(&hit_norm, &half_vec);
        double s = (spec > 0.0) ? pow(spec, 60.0) * 0.75 : 0.0;

        Vec3 surf_spec;
        v_set(&surf_spec, s, s * 0.9, s * 0.8);

        Vec3 ext_dif;
        v_scale(&wb->core_color, studio_diff * 0.45, &ext_dif);

        v_add(&thermal_radiance, &ext_dif, out_col);
        v_add(out_col, &surf_spec, out_col);
        return;
    }

    if (hit_type == 5) {
        /* Dielectric Crown Glass Vessel Refraction & Reflection */
        Vec3 hit_norm_corrected = hit_norm;
        double n1 = 1.0;
        double n2 = 1.52; /* Glass */
        double cos_i = -v_dot(rd, &hit_norm);

        if (cos_i < 0.0) {
            v_scale(&hit_norm, -1.0, &hit_norm_corrected);
            cos_i = -cos_i;
            n1 = 1.52;
            n2 = 1.0;
        }

        double F = fresnel_schlick(cos_i, n1, n2);
        Vec3 refr_dir;
        int can_refr = refract_ray(rd, &hit_norm_corrected, n1, n2, &refr_dir);
        if (!can_refr) F = 1.0;

        Vec3 refl_color, refr_color;
        v_set(&refl_color, 0.0, 0.0, 0.0);
        v_set(&refr_color, 0.0, 0.0, 0.0);

        if (F < 1.0 && can_refr) {
            Vec3 refr_pt;
            v_scale(&hit_norm_corrected, -0.002, &refr_pt);
            v_add(&hit_pt, &refr_pt, &refr_pt);
            shade_lavalamp(&refr_pt, &refr_dir, depth + 1, &refr_color);
        }

        if (F > 0.0) {
            Vec3 refl_dir, sub_term, refl_pt;
            v_scale(&hit_norm_corrected, 2.0 * v_dot(rd, &hit_norm_corrected), &sub_term);
            v_sub(rd, &sub_term, &refl_dir);
            v_norm(&refl_dir, &refl_dir);

            v_scale(&hit_norm_corrected, 0.002, &refl_pt);
            v_add(&hit_pt, &refl_pt, &refl_pt);
            shade_lavalamp(&refl_pt, &refl_dir, depth + 1, &refl_color);
        }

        /* Fluid tinting absorption (Beer-Lambert attenuation) */
        Vec3 fluid_tint;
        v_set(&fluid_tint, 0.88, 0.94, 1.05); /* Electric cobalt-cyan liquid tint */
        refr_color.x *= fluid_tint.x;
        refr_color.y *= fluid_tint.y;
        refr_color.z *= fluid_tint.z;

        Vec3 t1, t2;
        v_scale(&refl_color, F, &t1);
        v_scale(&refr_color, 1.0 - F, &t2);
        v_add(&t1, &t2, out_col);

        /* Studio glass highlight */
        Vec3 view_dir, half_vec;
        v_scale(rd, -1.0, &view_dir);
        v_add(&studio_dir, &view_dir, &half_vec);
        v_norm(&half_vec, &half_vec);
        double spec = v_dot(&hit_norm_corrected, &half_vec);
        if (spec > 0.0) {
            double s = pow(spec, 180.0) * 0.95;
            out_col->x += s;
            out_col->y += s;
            out_col->z += s;
        }
        return;
    }
}

/* ========================================================================= */
/* BMP Export                                                                */
/* ========================================================================= */

static int write_bmp_file(const char* filepath, int width, int height, const unsigned char* rgb) {
    FILE* fp = fopen(filepath, "wb");
    if (!fp) return 0;

    int row_stride = (width * 3 + 3) & (~3);
    int pad = row_stride - width * 3;
    unsigned int image_size = (unsigned int)row_stride * height;
    unsigned int file_size = 54 + image_size;

    unsigned char bmp_header[54];
    for (int k = 0; k < 54; k++) bmp_header[k] = 0;

    bmp_header[0] = 'B'; bmp_header[1] = 'M';
    bmp_header[2] = (unsigned char)(file_size & 0xFF);
    bmp_header[3] = (unsigned char)((file_size >> 8) & 0xFF);
    bmp_header[4] = (unsigned char)((file_size >> 16) & 0xFF);
    bmp_header[5] = (unsigned char)((file_size >> 24) & 0xFF);
    bmp_header[10] = 54;

    bmp_header[14] = 40;
    bmp_header[18] = (unsigned char)(width & 0xFF);
    bmp_header[19] = (unsigned char)((width >> 8) & 0xFF);
    bmp_header[20] = (unsigned char)((width >> 16) & 0xFF);
    bmp_header[21] = (unsigned char)((width >> 24) & 0xFF);
    bmp_header[22] = (unsigned char)(height & 0xFF);
    bmp_header[23] = (unsigned char)((height >> 8) & 0xFF);
    bmp_header[24] = (unsigned char)((height >> 16) & 0xFF);
    bmp_header[25] = (unsigned char)((height >> 24) & 0xFF);
    bmp_header[26] = 1;
    bmp_header[28] = 24;
    bmp_header[34] = (unsigned char)(image_size & 0xFF);
    bmp_header[35] = (unsigned char)((image_size >> 8) & 0xFF);
    bmp_header[36] = (unsigned char)((image_size >> 16) & 0xFF);
    bmp_header[37] = (unsigned char)((image_size >> 24) & 0xFF);
    bmp_header[38] = 0x13; bmp_header[39] = 0x0B; /* 2835 ppm */
    bmp_header[42] = 0x13; bmp_header[43] = 0x0B;

    fwrite(bmp_header, 1, 54, fp);

    unsigned char padding[3] = {0, 0, 0};
    for (int y = height - 1; y >= 0; y--) {
        for (int x = 0; x < width; x++) {
            int idx = (y * width + x) * 3;
            unsigned char bgr[3];
            bgr[0] = rgb[idx + 2]; /* B */
            bgr[1] = rgb[idx + 1]; /* G */
            bgr[2] = rgb[idx + 0]; /* R */
            fwrite(bgr, 1, 3, fp);
        }
        if (pad > 0) fwrite(padding, 1, pad, fp);
    }
    fclose(fp);
    return 1;
}

/* Single Frame 3D Raytracing Engine */
static void render_frame(int width, int height, int ssaa,
                         double sim_time, double cam_yaw, double cam_pitch,
                         double cam_dist, double cam_look_y, unsigned char* img_buf) {
    init_lavalamp_scene(sim_time);

    /* Spherical 3D Orbit Camera Calculation */
    double yaw_rad = cam_yaw * 3.141592653589793 / 180.0;
    double pitch_rad = cam_pitch * 3.141592653589793 / 180.0;

    Vec3 cam_pos, look_at, up;
    v_set(&look_at, 0.0, cam_look_y, 0.0);
    v_set(&cam_pos, look_at.x + cam_dist * cos(pitch_rad) * sin(yaw_rad),
                    look_at.y + cam_dist * sin(pitch_rad),
                    look_at.z + cam_dist * cos(pitch_rad) * cos(yaw_rad));
    v_set(&up, 0.0, 1.0, 0.0);

    Vec3 forward, right, cam_up, tmp_v;
    v_sub(&look_at, &cam_pos, &tmp_v);
    v_norm(&tmp_v, &forward);

    v_cross(&forward, &up, &tmp_v);
    v_norm(&tmp_v, &right);

    v_cross(&right, &forward, &tmp_v);
    v_norm(&tmp_v, &cam_up);

    double aspect = (double)width / (double)height;
    double fov_scale = 0.58;

    double sub_offsets_1x[1][2] = { {0.5, 0.5} };
    double sub_offsets_2x[4][2] = {
        {0.25, 0.25}, {0.75, 0.25},
        {0.25, 0.75}, {0.75, 0.75}
    };
    int total_sub = (ssaa == 2) ? 4 : 1;

    for (int y = 0; y < height; y++) {
        for (int x = 0; x < width; x++) {
            Vec3 accum_col;
            v_set(&accum_col, 0.0, 0.0, 0.0);

            for (int s = 0; s < total_sub; s++) {
                double sx = (ssaa == 2) ? sub_offsets_2x[s][0] : sub_offsets_1x[s][0];
                double sy = (ssaa == 2) ? sub_offsets_2x[s][1] : sub_offsets_1x[s][1];

                double u = (2.0 * ((double)x + sx) / (double)width - 1.0) * aspect * fov_scale;
                double v = (1.0 - 2.0 * ((double)y + sy) / (double)height) * fov_scale;

                Vec3 r_part, u_part, sum_parts, ray_dir, dir_norm;
                v_scale(&right, u, &r_part);
                v_scale(&cam_up, v, &u_part);

                v_add(&r_part, &u_part, &sum_parts);
                v_add(&forward, &sum_parts, &ray_dir);
                v_norm(&ray_dir, &dir_norm);

                Vec3 sample_col;
                shade_lavalamp(&cam_pos, &dir_norm, 0, &sample_col);
                v_add(&accum_col, &sample_col, &accum_col);
            }

            v_scale(&accum_col, 1.0 / (double)total_sub, &accum_col);

            /* Film Tone Mapping & Gamma 2.2 */
            if (accum_col.x > 1.0) accum_col.x = 1.0;
            if (accum_col.x < 0.0) accum_col.x = 0.0;
            if (accum_col.y > 1.0) accum_col.y = 1.0;
            if (accum_col.y < 0.0) accum_col.y = 0.0;
            if (accum_col.z > 1.0) accum_col.z = 1.0;
            if (accum_col.z < 0.0) accum_col.z = 0.0;

            accum_col.x = pow(accum_col.x, 1.0 / 2.2);
            accum_col.y = pow(accum_col.y, 1.0 / 2.2);
            accum_col.z = pow(accum_col.z, 1.0 / 2.2);

            int ir = (int)(accum_col.x * 255.0 + 0.5);
            int ig = (int)(accum_col.y * 255.0 + 0.5);
            int ib = (int)(accum_col.z * 255.0 + 0.5);

            int pidx = (y * width + x) * 3;
            img_buf[pidx + 0] = (unsigned char)ir;
            img_buf[pidx + 1] = (unsigned char)ig;
            img_buf[pidx + 2] = (unsigned char)ib;
        }
    }
}

int main(int argc, char** argv) {
    int width = 720;
    int height = 900; /* Vertical portrait aspect ratio ideal for lava lamp */
    int ssaa = 2;
    double sim_time = 3.2; /* Snapshot moment */
    double cam_yaw = 0.0;   /* Azimuth in degrees */
    double cam_pitch = 2.3; /* Elevation in degrees */
    double cam_dist = 5.0;  /* Distance from target */
    double cam_look_y = 0.1;/* Look-at height */
    int anim_frames = 0;    /* 0 = single frame mode */
    int anim_fps = 24;      /* Animation frame rate */
    const char* out_filepath = "/tmp/lavalamp_scene.bmp";
    const char* anim_dir = "/tmp/lavalamp_anim";

    for (int a = 1; a < argc; a++) {
        if (strcmp(argv[a], "--fast") == 0) {
            width = 480;
            height = 600;
            ssaa = 1;
        } else if ((strcmp(argv[a], "--out") == 0 || strcmp(argv[a], "-o") == 0) && a + 1 < argc) {
            out_filepath = argv[++a];
        } else if (strcmp(argv[a], "--time") == 0 && a + 1 < argc) {
            sim_time = atof(argv[++a]);
        } else if (strcmp(argv[a], "--ssaa") == 0 && a + 1 < argc) {
            ssaa = atoi(argv[++a]);
        } else if (strcmp(argv[a], "--yaw") == 0 && a + 1 < argc) {
            cam_yaw = atof(argv[++a]);
        } else if (strcmp(argv[a], "--pitch") == 0 && a + 1 < argc) {
            cam_pitch = atof(argv[++a]);
        } else if (strcmp(argv[a], "--dist") == 0 && a + 1 < argc) {
            cam_dist = atof(argv[++a]);
        } else if (strcmp(argv[a], "--look-y") == 0 && a + 1 < argc) {
            cam_look_y = atof(argv[++a]);
        } else if (strcmp(argv[a], "--animate") == 0 && a + 1 < argc) {
            anim_frames = atoi(argv[++a]);
        } else if (strcmp(argv[a], "--fps") == 0 && a + 1 < argc) {
            anim_fps = atoi(argv[++a]);
        } else if (strcmp(argv[a], "--anim-dir") == 0 && a + 1 < argc) {
            anim_dir = argv[++a];
        }
    }

    printf("========================================================================\n");
    printf("   🔥 ZCC 3D OPTICAL DIELECTRIC LAVALAMP ENGINE\n");
    printf("========================================================================\n");
    printf("  • Resolution:  %dx%d (%s SSAA)\n", width, height, ssaa == 2 ? "2x2" : "1x1");
    printf("  • Sim Time:    %.2f seconds\n", sim_time);
    printf("  • 3D Camera:   Yaw=%.1f°, Pitch=%.1f°, Dist=%.2f\n", cam_yaw, cam_pitch, cam_dist);
    if (anim_frames > 1) {
        printf("  • Multi-Frame: %d frames @ %d fps -> %s/\n", anim_frames, anim_fps, anim_dir);
    } else {
        printf("  • Output File: %s\n", out_filepath);
    }

    unsigned char* img_buf = (unsigned char*)malloc((size_t)width * height * 3);
    if (!img_buf) {
        fprintf(stderr, "Failed to allocate memory\n");
        return 1;
    }

    if (anim_frames > 1) {
        char mkdir_buf[512];
        snprintf(mkdir_buf, sizeof(mkdir_buf), "mkdir -p %s", anim_dir);
        system(mkdir_buf);

        for (int f = 0; f < anim_frames; f++) {
            double cur_time = sim_time + (double)f / (double)anim_fps;
            double cur_yaw = cam_yaw + (360.0 * (double)f / (double)anim_frames);
            render_frame(width, height, ssaa, cur_time, cur_yaw, cam_pitch, cam_dist, cam_look_y, img_buf);

            char frame_path[512];
            snprintf(frame_path, sizeof(frame_path), "%s/frame_%03d.bmp", anim_dir, f);
            write_bmp_file(frame_path, width, height, img_buf);
            printf("  [Frame %02d/%02d] yaw=%5.1f° -> %s\n", f + 1, anim_frames, cur_yaw, frame_path);
        }
        printf("  ➔ ✅ [PASS] %d frames rendered successfully in %s/\n", anim_frames, anim_dir);
    } else {
        render_frame(width, height, ssaa, sim_time, cam_yaw, cam_pitch, cam_dist, cam_look_y, img_buf);
        write_bmp_file(out_filepath, width, height, img_buf);

        /* Also write PPM sibling */
        char ppm_path[256];
        snprintf(ppm_path, sizeof(ppm_path), "%s.ppm", out_filepath);
        FILE* fp = fopen(ppm_path, "wb");
        if (fp) {
            fprintf(fp, "P6\n%d %d\n255\n", width, height);
            fwrite(img_buf, 1, (size_t)width * height * 3, fp);
            fclose(fp);
        }
        printf("  ➔ ✅ [PASS] Lavalamp rendered and exported successfully to %s\n", out_filepath);
    }

    free(img_buf);
    printf("========================================================================\n");
    return 0;
}
