#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

double sqrt(double x);
double pow(double x, double y);
double floor(double x);
double fabs(double x);

typedef struct { double x, y, z; } Vec3;
typedef struct {
    Vec3 c;
    double r;
    Vec3 color;
    double reflectivity;
    double spec_exp;
    double transparency; /* 0.0 = opaque, 1.0 = full dielectric glass */
    double ior;          /* Index of Refraction: 1.52 for crown glass */
} Sphere;

/* 100% Alias-Safe Vector Math */
static void v_set(Vec3 *out, double x, double y, double z) {
    out->x = x; out->y = y; out->z = z;
}

static void v_add(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    double rx = a->x + b->x;
    double ry = a->y + b->y;
    double rz = a->z + b->z;
    v_set(out, rx, ry, rz);
}

static void v_sub(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    double rx = a->x - b->x;
    double ry = a->y - b->y;
    double rz = a->z - b->z;
    v_set(out, rx, ry, rz);
}

static void v_scale(const Vec3 *a, double s, Vec3 *out) {
    double rx = a->x * s;
    double ry = a->y * s;
    double rz = a->z * s;
    v_set(out, rx, ry, rz);
}

static double v_dot(const Vec3 *a, const Vec3 *b) {
    return a->x * b->x + a->y * b->y + a->z * b->z;
}

static void v_cross(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    double rx = a->y * b->z - a->z * b->y;
    double ry = a->z * b->x - a->x * b->z;
    double rz = a->x * b->y - a->y * b->x;
    v_set(out, rx, ry, rz);
}

static double v_len(const Vec3 *v) {
    double d = v_dot(v, v);
    return d > 0.0 ? sqrt(d) : 0.0;
}

static void v_norm(const Vec3 *v, Vec3 *out) {
    double l = v_len(v);
    if (l > 1e-9) {
        v_scale(v, 1.0 / l, out);
    } else {
        v_set(out, 0.0, 0.0, 0.0);
    }
}

#define NUM_SPHERES 5
static Sphere spheres[NUM_SPHERES];

static void init_scene() {
    /* 1. Center Crystal Glass Dielectric Sphere (Fresnel Refraction + Highlight) */
    v_set(&spheres[0].c, 0.0, 0.0, -5.0);
    spheres[0].r = 1.0;
    v_set(&spheres[0].color, 0.95, 0.98, 1.0);
    spheres[0].reflectivity = 0.15;
    spheres[0].spec_exp = 200.0;
    spheres[0].transparency = 0.92;
    spheres[0].ior = 1.52; /* Optical Crown Glass */

    /* 2. Left Polished Ruby Sphere */
    v_set(&spheres[1].c, -2.4, -0.1, -5.5);
    spheres[1].r = 0.9;
    v_set(&spheres[1].color, 0.95, 0.18, 0.28);
    spheres[1].reflectivity = 0.35;
    spheres[1].spec_exp = 80.0;
    spheres[1].transparency = 0.0;
    spheres[1].ior = 1.0;

    /* 3. Right Sapphire Chrome Mirror Sphere */
    v_set(&spheres[2].c, 2.4, -0.1, -5.5);
    spheres[2].r = 0.9;
    v_set(&spheres[2].color, 0.25, 0.60, 0.98);
    spheres[2].reflectivity = 0.85;
    spheres[2].spec_exp = 140.0;
    spheres[2].transparency = 0.0;
    spheres[2].ior = 1.0;

    /* 4. Small Gold Amber Gem in Foreground */
    v_set(&spheres[3].c, 0.9, -0.6, -3.8);
    spheres[3].r = 0.4;
    v_set(&spheres[3].color, 0.98, 0.78, 0.15);
    spheres[3].reflectivity = 0.30;
    spheres[3].spec_exp = 100.0;
    spheres[3].transparency = 0.65;
    spheres[3].ior = 1.45; /* Natural Amber */

    /* 5. Deep Emerald Orb in Background */
    v_set(&spheres[4].c, -0.8, -0.5, -3.4);
    spheres[4].r = 0.35;
    v_set(&spheres[4].color, 0.15, 0.90, 0.45);
    spheres[4].reflectivity = 0.40;
    spheres[4].spec_exp = 90.0;
    spheres[4].transparency = 0.0;
    spheres[4].ior = 1.0;
}

static double hit_sphere(const Sphere *s, const Vec3 *ro, const Vec3 *rd) {
    Vec3 oc;
    v_sub(ro, &s->c, &oc);
    double a = v_dot(rd, rd);
    double b = 2.0 * v_dot(&oc, rd);
    double c = v_dot(&oc, &oc) - s->r * s->r;
    double disc = b * b - 4.0 * a * c;
    if (disc < 0.0) return -1.0;
    double sq = sqrt(disc);
    double t0 = (-b - sq) / (2.0 * a);
    double t1 = (-b + sq) / (2.0 * a);
    if (t0 > 0.001) return t0;
    if (t1 > 0.001) return t1;
    return -1.0;
}

/* Dielectric Snell's Law Vector Refraction */
static int refract_ray(const Vec3 *rd, const Vec3 *norm, double n1, double n2, Vec3 *out_refr) {
    double eta = n1 / n2;
    double cos_i = -v_dot(norm, rd);
    double sin2_t = eta * eta * (1.0 - cos_i * cos_i);
    if (sin2_t > 1.0) {
        return 0; /* Total Internal Reflection (TIR) */
    }
    double cos_t = sqrt(1.0 - sin2_t);
    Vec3 p1, p2;
    v_scale(rd, eta, &p1);
    v_scale(norm, (eta * cos_i - cos_t), &p2);
    v_add(&p1, &p2, out_refr);
    v_norm(out_refr, out_refr);
    return 1;
}

/* Schlick Fresnel Approximation */
static double fresnel_schlick(double cos_i, double n1, double n2) {
    double r0 = (n1 - n2) / (n1 + n2);
    r0 = r0 * r0;
    double x = 1.0 - cos_i;
    if (x < 0.0) x = 0.0;
    if (x > 1.0) x = 1.0;
    return r0 + (1.0 - r0) * (x * x * x * x * x);
}

/* 9-point Stratified Light Disk for Soft Area Shadows */
static const double light_disk_u[9] = { 0.0, -0.65, 0.65, -0.65, 0.65, 0.0, -0.45, 0.45, 0.0 };
static const double light_disk_v[9] = { 0.0, -0.65, -0.65, 0.65, 0.65, -0.75, 0.0, 0.0, 0.75 };

static void shade(const Vec3 *ro, const Vec3 *rd, int depth, Vec3 *out_col) {
    if (depth > 4) {
        v_set(out_col, 0.04, 0.06, 0.10);
        return;
    }

    double nearest_t = 1e9;
    int hit_sphere_idx = -1;
    int hit_floor = 0;

    int i;
    for (i = 0; i < NUM_SPHERES; i++) {
        double t = hit_sphere(&spheres[i], ro, rd);
        if (t > 0.001 && t < nearest_t) {
            nearest_t = t;
            hit_sphere_idx = i;
        }
    }

    /* Flat Plane at Y = -1.0 */
    if (rd->y < -0.001) {
        double t_plane = (-1.0 - ro->y) / rd->y;
        if (t_plane > 0.001 && t_plane < nearest_t) {
            nearest_t = t_plane;
            hit_floor = 1;
            hit_sphere_idx = -1;
        }
    }

    /* Background Sky Dome (Horizon gradient) */
    if (hit_sphere_idx == -1 && !hit_floor) {
        double t = 0.5 * (rd->y + 1.0);
        if (t < 0.0) t = 0.0;
        if (t > 1.0) t = 1.0;
        Vec3 sky1, sky2, t1, t2;
        v_set(&sky1, 0.95, 0.96, 0.98);   /* Horizon Warm White */
        v_set(&sky2, 0.32, 0.55, 0.92);   /* Deep Azure Sky */
        v_scale(&sky1, 1.0 - t, &t1);
        v_scale(&sky2, t, &t2);
        v_add(&t1, &t2, out_col);
        return;
    }

    Vec3 hit_pt, step;
    v_scale(rd, nearest_t, &step);
    v_add(ro, &step, &hit_pt);

    Vec3 norm, base_col;
    double refl = 0.0;
    double spec_exp = 10.0;
    double transp = 0.0;
    double ior = 1.0;

    if (hit_floor) {
        v_set(&norm, 0.0, 1.0, 0.0);
        int tile_x = (int)floor(hit_pt.x * 0.8);
        int tile_z = (int)floor(hit_pt.z * 0.8);
        int check = (tile_x + tile_z) % 2;
        if (check < 0) check += 2;
        if (check == 0) {
            v_set(&base_col, 0.90, 0.92, 0.96); /* White Marble */
        } else {
            v_set(&base_col, 0.16, 0.20, 0.26); /* Dark Slate */
        }
        refl = 0.25;
        spec_exp = 30.0;
    } else {
        Sphere *sp = &spheres[hit_sphere_idx];
        Vec3 oc;
        v_sub(&hit_pt, &sp->c, &oc);
        v_norm(&oc, &norm);
        base_col = sp->color;
        refl = sp->reflectivity;
        spec_exp = sp->spec_exp;
        transp = sp->transparency;
        ior = sp->ior;
    }

    /* Key Light Source */
    Vec3 light_center, light_dir, light_vec;
    v_set(&light_center, 4.0, 8.0, 2.0);
    v_sub(&light_center, &hit_pt, &light_vec);
    v_norm(&light_vec, &light_dir);

    /* Soft Shadow Multi-Sampling across Area Light */
    Vec3 shadow_pt;
    v_scale(&norm, 0.001, &shadow_pt);
    v_add(&hit_pt, &shadow_pt, &shadow_pt);

    double shadow_visible = 0.0;
    double light_radius = 0.70;
    for (int s = 0; s < 9; s++) {
        Vec3 cur_light_pos, sample_vec, sample_dir;
        v_set(&cur_light_pos, light_center.x + light_disk_u[s] * light_radius,
                              light_center.y,
                              light_center.z + light_disk_v[s] * light_radius);
        v_sub(&cur_light_pos, &shadow_pt, &sample_vec);
        double dist_to_l = v_len(&sample_vec);
        v_norm(&sample_vec, &sample_dir);

        int in_shadow = 0;
        for (i = 0; i < NUM_SPHERES; i++) {
            if (spheres[i].transparency > 0.5) continue; /* Glass casts soft caustic / negligible occlusion */
            double t = hit_sphere(&spheres[i], &shadow_pt, &sample_dir);
            if (t > 0.001 && t < dist_to_l) {
                in_shadow = 1;
                break;
            }
        }
        if (!in_shadow) {
            shadow_visible += (1.0 / 9.0);
        }
    }

    /* Ambient */
    Vec3 ambient;
    v_scale(&base_col, 0.18, &ambient);

    /* Diffuse with Soft Shadows */
    double diff = v_dot(&norm, &light_dir);
    if (diff < 0.0) diff = 0.0;
    double shadow_mult = 0.10 + 0.90 * shadow_visible;
    diff *= shadow_mult;
    Vec3 diffuse;
    v_scale(&base_col, diff * 0.85, &diffuse);

    /* Blinn-Phong Specular Highlight */
    Vec3 spec;
    v_set(&spec, 0.0, 0.0, 0.0);
    if (diff > 0.0) {
        Vec3 view_dir, half_vec;
        v_scale(rd, -1.0, &view_dir);
        v_add(&light_dir, &view_dir, &half_vec);
        v_norm(&half_vec, &half_vec);

        double spec_dot = v_dot(&norm, &half_vec);
        if (spec_dot > 0.0) {
            double s = pow(spec_dot, spec_exp);
            s *= shadow_visible;
            v_set(&spec, s * 0.9, s * 0.9, s * 0.9);
        }
    }

    Vec3 local_color;
    v_add(&ambient, &diffuse, &local_color);
    v_add(&local_color, &spec, &local_color);

    /* Dielectric Refraction & Fresnel Reflection */
    if (transp > 0.0 && depth < 4) {
        Vec3 hit_norm = norm;
        double n1 = 1.0;
        double n2 = ior;
        double cos_i = -v_dot(rd, &norm);

        if (cos_i < 0.0) {
            /* Ray is inside sphere, exiting to outside */
            v_scale(&norm, -1.0, &hit_norm);
            cos_i = -cos_i;
            n1 = ior;
            n2 = 1.0;
        }

        double F = fresnel_schlick(cos_i, n1, n2);
        Vec3 refr_dir;
        int can_refract = refract_ray(rd, &hit_norm, n1, n2, &refr_dir);
        if (!can_refract) {
            F = 1.0; /* Total internal reflection */
        }

        Vec3 refr_color, refl_color;
        v_set(&refr_color, 0.0, 0.0, 0.0);
        v_set(&refl_color, 0.0, 0.0, 0.0);

        if (F < 1.0 && can_refract) {
            Vec3 refr_origin;
            v_scale(&hit_norm, -0.001, &refr_origin);
            v_add(&hit_pt, &refr_origin, &refr_origin);
            shade(&refr_origin, &refr_dir, depth + 1, &refr_color);
        }

        if (F > 0.0) {
            Vec3 refl_dir, sub_term, refl_origin;
            v_scale(&hit_norm, 2.0 * v_dot(rd, &hit_norm), &sub_term);
            v_sub(rd, &sub_term, &refl_dir);
            v_norm(&refl_dir, &refl_dir);

            v_scale(&hit_norm, 0.001, &refl_origin);
            v_add(&hit_pt, &refl_origin, &refl_origin);
            shade(&refl_origin, &refl_dir, depth + 1, &refl_color);
        }

        Vec3 dielectric_blend, t1, t2;
        v_scale(&refl_color, F, &t1);
        v_scale(&refr_color, 1.0 - F, &t2);
        v_add(&t1, &t2, &dielectric_blend);

        /* Tint by sphere body color */
        dielectric_blend.x *= base_col.x;
        dielectric_blend.y *= base_col.y;
        dielectric_blend.z *= base_col.z;

        Vec3 final_trans, final_local;
        v_scale(&dielectric_blend, transp, &final_trans);
        v_scale(&local_color, 1.0 - transp, &final_local);
        v_add(&final_trans, &final_local, out_col);
        v_add(out_col, &spec, out_col); /* Add high-energy specular highlight on glass surface */
        return;
    }

    /* Opaque Recursive Reflection */
    if (refl > 0.0 && depth < 4) {
        double d = v_dot(rd, &norm);
        Vec3 refl_dir, sub_term, refl_color;
        v_scale(&norm, 2.0 * d, &sub_term);
        v_sub(rd, &sub_term, &refl_dir);
        v_norm(&refl_dir, &refl_dir);

        shade(&shadow_pt, &refl_dir, depth + 1, &refl_color);

        Vec3 t1, t2;
        v_scale(&local_color, 1.0 - refl, &t1);
        v_scale(&refl_color, refl, &t2);
        v_add(&t1, &t2, out_col);
    } else {
        *out_col = local_color;
    }
}

/* BMP Image File Exporter */
static int write_bmp(const char* filepath, int width, int height, const unsigned char* rgb) {
    FILE* fp = fopen(filepath, "wb");
    if (!fp) return 0;

    int row_stride = (width * 3 + 3) & (~3);
    int pad = row_stride - width * 3;
    unsigned int image_size = (unsigned int)row_stride * height;
    unsigned int file_size = 54 + image_size;

    unsigned char bmp_header[54];
    for (int k = 0; k < 54; k++) bmp_header[k] = 0;

    bmp_header[0] = 'B';
    bmp_header[1] = 'M';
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
    bmp_header[38] = 0x13; bmp_header[39] = 0x0B;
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
        if (pad > 0) {
            fwrite(padding, 1, pad, fp);
        }
    }
    fclose(fp);
    return 1;
}

int main(int argc, char** argv) {
    int width = 800;
    int height = 450;
    int ssaa = 2; /* 2x2 = 4 samples per pixel for anti-aliasing */
    const char* out_filepath = NULL;

    for (int a = 1; a < argc; a++) {
        if (strcmp(argv[a], "--fast") == 0) {
            width = 640;
            height = 360;
            ssaa = 1;
        } else if ((strcmp(argv[a], "--out") == 0 || strcmp(argv[a], "-o") == 0) && a + 1 < argc) {
            out_filepath = argv[++a];
        } else if (strcmp(argv[a], "--ssaa") == 0 && a + 1 < argc) {
            ssaa = atoi(argv[++a]);
        }
    }

    init_scene();

    unsigned char* img_buf = (unsigned char*)malloc((size_t)width * height * 3);
    if (!img_buf) {
        fprintf(stderr, "Failed to allocate memory for raytracer image buffer\n");
        return 1;
    }

    /* Camera at (0, 0.8, 2.5) looking towards (0, 0, -5) */
    Vec3 cam_pos, look_at, up;
    v_set(&cam_pos, 0.0, 0.8, 2.5);
    v_set(&look_at, 0.0, 0.0, -5.0);
    v_set(&up, 0.0, 1.0, 0.0);

    Vec3 forward, right, cam_up, tmp_v;
    v_sub(&look_at, &cam_pos, &tmp_v);
    v_norm(&tmp_v, &forward);

    v_cross(&forward, &up, &tmp_v);
    v_norm(&tmp_v, &right);

    v_cross(&right, &forward, &tmp_v);
    v_norm(&tmp_v, &cam_up);

    double aspect = (double)width / (double)height;
    double fov_scale = 0.60;

    /* Subpixel sample offsets */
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
                shade(&cam_pos, &dir_norm, 0, &sample_col);
                v_add(&accum_col, &sample_col, &accum_col);
            }

            v_scale(&accum_col, 1.0 / (double)total_sub, &accum_col);

            /* Tone Mapping & Gamma 2.2 */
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

    /* Always write /tmp/raytracer_scene.bmp for instant artifact verification */
    write_bmp("/tmp/raytracer_scene.bmp", width, height, img_buf);

    if (out_filepath) {
        if (strstr(out_filepath, ".bmp") != NULL) {
            write_bmp(out_filepath, width, height, img_buf);
        } else {
            FILE* fp = fopen(out_filepath, "wb");
            if (fp) {
                fprintf(fp, "P6\n%d %d\n255\n", width, height);
                fwrite(img_buf, 1, (size_t)width * height * 3, fp);
                fclose(fp);
            }
        }
    } else {
        /* Standard PPM output to stdout for backwards compatibility */
        printf("P3\n%d %d\n255\n", width, height);
        for (int i = 0; i < width * height; i++) {
            int pidx = i * 3;
            printf("%d %d %d\n", img_buf[pidx], img_buf[pidx + 1], img_buf[pidx + 2]);
        }
    }

    free(img_buf);
    return 0;
}
