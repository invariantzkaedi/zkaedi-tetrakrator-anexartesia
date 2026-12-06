#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <pthread.h>

double sqrt(double x);
double pow(double x, double y);
double floor(double x);
double fabs(double x);
double sin(double x);
double cos(double x);

#define WIDTH 1920
#define HEIGHT 1080
#define NUM_THREADS 8
#define SAMPLES_PER_PIXEL 4
#define MAX_DEPTH 5

typedef struct { double x, y, z; } Vec3;

typedef enum {
    MAT_DIFFUSE,
    MAT_METAL,
    MAT_GLASS
} MaterialType;

typedef struct {
    Vec3 c;
    double r;
    Vec3 color;
    MaterialType mat_type;
    double reflectivity;
    double roughness;
    double ior;          /* 1.52 base IOR for glass */
    double spec_exp;
} Sphere;

typedef struct {
    Vec3 c;
    double r_major;
    double r_minor;
    Vec3 color;
    double reflectivity;
    double spec_exp;
} Torus;

/* 100% Alias-Safe Vector Library */
static void v_set(Vec3 *out, double x, double y, double z) { out->x = x; out->y = y; out->z = z; }
static void v_add(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    double rx = a->x + b->x; double ry = a->y + b->y; double rz = a->z + b->z;
    v_set(out, rx, ry, rz);
}
static void v_sub(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    double rx = a->x - b->x; double ry = a->y - b->y; double rz = a->z - b->z;
    v_set(out, rx, ry, rz);
}
static void v_scale(const Vec3 *a, double s, Vec3 *out) {
    double rx = a->x * s; double ry = a->y * s; double rz = a->z * s;
    v_set(out, rx, ry, rz);
}
static void v_modulate(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    double rx = a->x * b->x; double ry = a->y * b->y; double rz = a->z * b->z;
    v_set(out, rx, ry, rz);
}
static double v_dot(const Vec3 *a, const Vec3 *b) { return a->x * b->x + a->y * b->y + a->z * b->z; }
static void v_cross(const Vec3 *a, const Vec3 *b, Vec3 *out) {
    double rx = a->y * b->z - a->z * b->y;
    double ry = a->z * b->x - a->x * b->z;
    double rz = a->x * b->y - a->y * b->x;
    v_set(out, rx, ry, rz);
}
static double v_len(const Vec3 *v) { double d = v_dot(v, v); return d > 0.0 ? sqrt(d) : 0.0; }
static void v_norm(const Vec3 *v, Vec3 *out) {
    double l = v_len(v);
    if (l > 1e-9) v_scale(v, 1.0 / l, out);
    else v_set(out, 0.0, 0.0, 0.0);
}
static void v_reflect(const Vec3 *I, const Vec3 *N, Vec3 *out) {
    double d = v_dot(I, N);
    Vec3 sub_term;
    v_scale(N, 2.0 * d, &sub_term);
    v_sub(I, &sub_term, out);
    v_norm(out, out);
}
static int v_refract(const Vec3 *I, const Vec3 *N, double eta, Vec3 *out) {
    double cos_i = -v_dot(I, N);
    double sin2_t = eta * eta * (1.0 - cos_i * cos_i);
    if (sin2_t > 1.0) return 0;
    double cos_t = sqrt(1.0 - sin2_t);
    Vec3 t1, t2;
    v_scale(I, eta, &t1);
    v_scale(N, eta * cos_i - cos_t, &t2);
    v_add(&t1, &t2, out);
    v_norm(out, out);
    return 1;
}
static double fresnel_schlick(double cos_theta, double ior) {
    double r0 = (1.0 - ior) / (1.0 + ior);
    r0 = r0 * r0;
    double m = 1.0 - cos_theta;
    return r0 + (1.0 - r0) * m * m * m * m * m;
}

/* Procedural Marble Noise */
static double hash_3d(double x, double y, double z) {
    double n = sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453;
    return n - floor(n);
}

static double marble_turbulence(Vec3 p) {
    double sum = 0.0;
    double weight = 1.0;
    double scale = 1.2;
    for (int i = 0; i < 4; i++) {
        sum = sum + weight * hash_3d(p.x * scale, p.y * scale, p.z * scale);
        scale = scale * 2.1;
        weight = weight * 0.5;
    }
    double v = sin(p.x * 2.0 + p.z * 1.5 + sum * 3.5);
    return 0.5 + 0.5 * v;
}

#define NUM_SPHERES 5
static Sphere spheres[NUM_SPHERES];
static Torus saturn_ring;

static void init_scene() {
    /* 1. Center Crystal Glass Orb */
    v_set(&spheres[0].c, 0.0, 0.1, -4.8);
    spheres[0].r = 1.1;
    v_set(&spheres[0].color, 0.98, 0.98, 1.0);
    spheres[0].mat_type = MAT_GLASS;
    spheres[0].reflectivity = 0.95;
    spheres[0].roughness = 0.0;
    spheres[0].ior = 1.52;
    spheres[0].spec_exp = 300.0;

    /* 2. Left Polished Ruby Mirror */
    v_set(&spheres[1].c, -2.5, 0.0, -5.6);
    spheres[1].r = 1.0;
    v_set(&spheres[1].color, 0.95, 0.15, 0.28);
    spheres[1].mat_type = MAT_METAL;
    spheres[1].reflectivity = 0.60;
    spheres[1].roughness = 0.02;
    spheres[1].ior = 1.0;
    spheres[1].spec_exp = 120.0;

    /* 3. Right Polished Sapphire Mirror */
    v_set(&spheres[2].c, 2.5, 0.0, -5.6);
    spheres[2].r = 1.0;
    v_set(&spheres[2].color, 0.15, 0.55, 0.98);
    spheres[2].mat_type = MAT_METAL;
    spheres[2].reflectivity = 0.65;
    spheres[2].roughness = 0.02;
    spheres[2].ior = 1.0;
    spheres[2].spec_exp = 150.0;

    /* 4. Foreground Brushed Gold Orb */
    v_set(&spheres[3].c, 0.95, -0.55, -3.6);
    spheres[3].r = 0.45;
    v_set(&spheres[3].color, 1.0, 0.82, 0.22);
    spheres[3].mat_type = MAT_METAL;
    spheres[3].reflectivity = 0.75;
    spheres[3].roughness = 0.05;
    spheres[3].ior = 1.0;
    spheres[3].spec_exp = 180.0;

    /* 5. Foreground Emerald Accent */
    v_set(&spheres[4].c, -1.05, -0.65, -3.4);
    spheres[4].r = 0.35;
    v_set(&spheres[4].color, 0.10, 0.95, 0.45);
    spheres[4].mat_type = MAT_DIFFUSE;
    spheres[4].reflectivity = 0.25;
    spheres[4].roughness = 0.0;
    spheres[4].ior = 1.0;
    spheres[4].spec_exp = 80.0;

    /* Saturn-Style Gold Halo Torus */
    v_set(&saturn_ring.c, 0.0, 0.1, -4.8);
    saturn_ring.r_major = 1.65;
    saturn_ring.r_minor = 0.07;
    v_set(&saturn_ring.color, 1.0, 0.88, 0.40);
    saturn_ring.reflectivity = 0.85;
    saturn_ring.spec_exp = 200.0;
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

/* Raymarch Torus Intersection */
static double map_torus(Vec3 p, const Torus *torus) {
    Vec3 local;
    v_sub(&p, &torus->c, &local);
    /* Incline ring by 25 degrees */
    double cos_a = 0.9063, sin_a = 0.4226;
    double ty = local.y * cos_a - local.z * sin_a;
    double tz = local.y * sin_a + local.z * cos_a;
    double qx = sqrt(local.x * local.x + tz * tz) - torus->r_major;
    double qy = ty;
    return sqrt(qx * qx + qy * qy) - torus->r_minor;
}

static double hit_torus(const Torus *torus, const Vec3 *ro, const Vec3 *rd, Vec3 *out_norm) {
    double t = 0.0;
    for (int step = 0; step < 48; step++) {
        Vec3 p, step_v;
        v_scale(rd, t, &step_v);
        v_add(ro, &step_v, &p);
        double d = map_torus(p, torus);
        if (d < 0.0008) {
            /* Compute normal via gradient */
            double eps = 0.001;
            Vec3 p_dx = p, p_dy = p, p_dz = p;
            p_dx.x = p_dx.x + eps; p_dy.y = p_dy.y + eps; p_dz.z = p_dz.z + eps;
            double gx = map_torus(p_dx, torus) - d;
            double gy = map_torus(p_dy, torus) - d;
            double gz = map_torus(p_dz, torus) - d;
            v_set(out_norm, gx, gy, gz);
            v_norm(out_norm, out_norm);
            return t;
        }
        t = t + d;
        if (t > 15.0) break;
    }
    return -1.0;
}

/* Lighting Setup */
static Vec3 key_light_pos = {5.0, 9.0, 2.0};
static Vec3 key_light_col = {1.25, 1.15, 1.0};

static Vec3 fill_light_pos = {-6.0, 6.0, 0.0};
static Vec3 fill_light_col = {0.38, 0.58, 0.90};

static void shade(const Vec3 *ro, const Vec3 *rd, int depth, Vec3 *out_col) {
    if (depth > MAX_DEPTH) {
        v_set(out_col, 0.08, 0.12, 0.18);
        return;
    }

    double nearest_t = 1e9;
    int hit_sphere_idx = -1;
    int hit_floor = 0;
    int hit_torus_flag = 0;
    Vec3 torus_normal;

    int i;
    for (i = 0; i < NUM_SPHERES; i++) {
        double t = hit_sphere(&spheres[i], ro, rd);
        if (t > 0.001 && t < nearest_t) {
            nearest_t = t;
            hit_sphere_idx = i;
        }
    }

    /* Torus intersection */
    Vec3 t_norm;
    double t_tor = hit_torus(&saturn_ring, ro, rd, &t_norm);
    if (t_tor > 0.001 && t_tor < nearest_t) {
        nearest_t = t_tor;
        hit_torus_flag = 1;
        hit_sphere_idx = -1;
        torus_normal = t_norm;
    }

    /* Infinite Flat Plane at Y = -1.0 */
    if (rd->y < -0.001) {
        double t_plane = (-1.0 - ro->y) / rd->y;
        if (t_plane > 0.001 && t_plane < nearest_t) {
            nearest_t = t_plane;
            hit_floor = 1;
            hit_sphere_idx = -1;
            hit_torus_flag = 0;
        }
    }

    /* Sky Gradient */
    if (hit_sphere_idx == -1 && !hit_floor && !hit_torus_flag) {
        double t = 0.5 * (rd->y + 1.0);
        Vec3 sky_bot, sky_top, t1, t2;
        v_set(&sky_bot, 0.88, 0.92, 0.98);
        v_set(&sky_top, 0.22, 0.48, 0.92);
        v_scale(&sky_bot, 1.0 - t, &t1);
        v_scale(&sky_top, t, &t2);
        v_add(&t1, &t2, out_col);
        return;
    }

    Vec3 hit_pt, step;
    v_scale(rd, nearest_t, &step);
    v_add(ro, &step, &hit_pt);

    Vec3 norm, base_col;
    MaterialType mtype = MAT_DIFFUSE;
    double refl = 0.0;
    double ior = 1.0;
    double spec_exp = 30.0;

    if (hit_torus_flag) {
        norm = torus_normal;
        base_col = saturn_ring.color;
        mtype = MAT_METAL;
        refl = saturn_ring.reflectivity;
        spec_exp = saturn_ring.spec_exp;
    } else if (hit_floor) {
        v_set(&norm, 0.0, 1.0, 0.0);
        mtype = MAT_DIFFUSE;
        int tile_x = (int)floor(hit_pt.x * 0.7);
        int tile_z = (int)floor(hit_pt.z * 0.7);
        int check = (tile_x + tile_z) % 2;
        if (check < 0) check += 2;

        double turb = marble_turbulence(hit_pt);
        if (check == 0) {
            /* Veined Italian Carrara Marble */
            double m = 0.85 + 0.15 * turb;
            v_set(&base_col, 0.92 * m, 0.93 * m, 0.96 * m);
        } else {
            /* Black Marquina Marble */
            double m = 0.14 + 0.10 * turb;
            v_set(&base_col, m * 1.1, m * 1.2, m * 1.4);
        }
        refl = 0.32;
        spec_exp = 50.0;
    } else {
        Sphere *sp = &spheres[hit_sphere_idx];
        Vec3 oc;
        v_sub(&hit_pt, &sp->c, &oc);
        v_norm(&oc, &norm);
        base_col = sp->color;
        mtype = sp->mat_type;
        refl = sp->reflectivity;
        ior = sp->ior;
        spec_exp = sp->spec_exp;
    }

    /* Chromatic Dispersion Glass Refraction (Red/Green/Blue Wavelength Splitting) */
    if (mtype == MAT_GLASS) {
        Vec3 outward_norm;
        double cos_i = v_dot(rd, &norm);
        int entering = 1;
        if (cos_i < 0.0) {
            outward_norm = norm;
            cos_i = -cos_i;
        } else {
            v_scale(&norm, -1.0, &outward_norm);
            entering = 0;
        }

        double fresnel = fresnel_schlick(cos_i, ior);
        Vec3 refl_dir, refl_color;
        v_reflect(rd, &outward_norm, &refl_dir);

        Vec3 offset_p, p_refl, p_refr;
        v_scale(&outward_norm, 0.001, &offset_p);
        v_add(&hit_pt, &offset_p, &p_refl);
        v_sub(&hit_pt, &offset_p, &p_refr);

        shade(&p_refl, &refl_dir, depth + 1, &refl_color);

        /* 3-Wavelength Dispersion Splitting: Red (1.51), Green (1.52), Blue (1.54) */
        double iors[3] = {1.505, 1.520, 1.540};
        Vec3 refr_channels[3];

        for (int c = 0; c < 3; c++) {
            double eta = entering ? (1.0 / iors[c]) : iors[c];
            Vec3 refr_dir, c_col;
            if (v_refract(rd, &outward_norm, eta, &refr_dir)) {
                shade(&p_refr, &refr_dir, depth + 1, &c_col);
            } else {
                c_col = refl_color;
            }
            refr_channels[c] = c_col;
        }

        Vec3 refr_final;
        v_set(&refr_final, refr_channels[0].x, refr_channels[1].y, refr_channels[2].z);

        Vec3 t1, t2;
        v_scale(&refl_color, fresnel, &t1);
        v_scale(&refr_final, 1.0 - fresnel, &t2);
        v_add(&t1, &t2, out_col);
        v_modulate(out_col, &base_col, out_col);
        return;
    }

    Vec3 shadow_pt;
    v_scale(&norm, 0.001, &shadow_pt);
    v_add(&hit_pt, &shadow_pt, &shadow_pt);

    Vec3 ambient;
    v_scale(&base_col, 0.12, &ambient);

    Vec3 direct_light;
    v_set(&direct_light, 0, 0, 0);

    Vec3 l_positions[2] = {key_light_pos, fill_light_pos};
    Vec3 l_colors[2] = {key_light_col, fill_light_col};

    /* Soft Penumbra Area Light Sampling (Multi-jittered) */
    for (int l = 0; l < 2; l++) {
        double light_intensity = 0.0;
        int shadow_samples = (l == 0) ? 4 : 2; /* 4 samples for primary sun */
        double light_radius = (l == 0) ? 0.35 : 0.20;

        for (int s = 0; s < shadow_samples; s++) {
            double jitter_x = ((double)(s % 2) - 0.5) * light_radius;
            double jitter_y = ((double)(s / 2) - 0.5) * light_radius;
            Vec3 sample_l_pos = l_positions[l];
            sample_l_pos.x = sample_l_pos.x + jitter_x;
            sample_l_pos.z = sample_l_pos.z + jitter_y;

            Vec3 l_dir, l_vec;
            v_sub(&sample_l_pos, &hit_pt, &l_vec);
            v_norm(&l_vec, &l_dir);

            int in_shadow = 0;
            for (i = 0; i < NUM_SPHERES; i++) {
                if (spheres[i].mat_type != MAT_GLASS) {
                    if (hit_sphere(&spheres[i], &shadow_pt, &l_dir) > 0.001) {
                        in_shadow = 1;
                        break;
                    }
                }
            }
            if (!in_shadow) light_intensity = light_intensity + (1.0 / (double)shadow_samples);
        }

        Vec3 l_dir, l_vec;
        v_sub(&l_positions[l], &hit_pt, &l_vec);
        v_norm(&l_vec, &l_dir);

        double diff = v_dot(&norm, &l_dir);
        if (diff < 0.0) diff = 0.0;
        diff = diff * (0.10 + 0.90 * light_intensity);

        Vec3 diff_col, lighted_base;
        v_modulate(&base_col, &l_colors[l], &lighted_base);
        v_scale(&lighted_base, diff * 0.75, &diff_col);
        v_add(&direct_light, &diff_col, &direct_light);

        if (light_intensity > 0.0 && diff > 0.0) {
            Vec3 view_dir, half_vec;
            v_scale(rd, -1.0, &view_dir);
            v_add(&l_dir, &view_dir, &half_vec);
            v_norm(&half_vec, &half_vec);

            double spec_dot = v_dot(&norm, &half_vec);
            if (spec_dot > 0.0) {
                double s = pow(spec_dot, spec_exp);
                Vec3 spec_col;
                v_scale(&l_colors[l], s * 0.85 * light_intensity, &spec_col);
                v_add(&direct_light, &spec_col, &direct_light);
            }
        }
    }

    Vec3 local_color;
    v_add(&ambient, &direct_light, &local_color);

    if (refl > 0.0 && depth < MAX_DEPTH) {
        Vec3 refl_dir, refl_color;
        v_reflect(rd, &norm, &refl_dir);
        shade(&shadow_pt, &refl_dir, depth + 1, &refl_color);

        Vec3 t1, t2;
        v_scale(&local_color, 1.0 - refl, &t1);
        v_scale(&refl_color, refl, &t2);
        v_add(&t1, &t2, out_col);
    } else {
        *out_col = local_color;
    }
}

/* Thread Work Context */
typedef struct {
    int start_y;
    int end_y;
    int width;
    int height;
    Vec3 cam_pos;
    Vec3 forward;
    Vec3 right;
    Vec3 cam_up;
    double aspect;
    double fov_scale;
    unsigned char *buffer;
} ThreadContext;

static void *render_thread_chunk(void *arg) {
    ThreadContext *ctx = (ThreadContext *)arg;

    for (int y = ctx->start_y; y < ctx->end_y; y++) {
        for (int x = 0; x < ctx->width; x++) {
            Vec3 sample_acc;
            v_set(&sample_acc, 0, 0, 0);

            for (int sy = 0; sy < 2; sy++) {
                for (int sx = 0; sx < 2; sx++) {
                    double fx = (double)x + (sx + 0.5) * 0.5;
                    double fy = (double)y + (sy + 0.5) * 0.5;

                    double u = (2.0 * fx / (double)ctx->width - 1.0) * ctx->aspect * ctx->fov_scale;
                    double v = (1.0 - 2.0 * fy / (double)ctx->height) * ctx->fov_scale;

                    Vec3 r_part, u_part, sum_parts, ray_dir, dir_norm, col;
                    v_scale(&ctx->right, u, &r_part);
                    v_scale(&ctx->cam_up, v, &u_part);

                    v_add(&r_part, &u_part, &sum_parts);
                    v_add(&ctx->forward, &sum_parts, &ray_dir);
                    v_norm(&ray_dir, &dir_norm);

                    shade(&ctx->cam_pos, &dir_norm, 0, &col);
                    v_add(&sample_acc, &col, &sample_acc);
                }
            }

            Vec3 col;
            v_scale(&sample_acc, 0.25, &col);

            double vx = ((double)x / (double)ctx->width - 0.5) * 2.0;
            double vy = ((double)y / (double)ctx->height - 0.5) * 2.0;
            double vig = 1.0 - (vx * vx + vy * vy) * 0.16;
            v_scale(&col, vig, &col);

            /* Gamma 2.2 */
            if (col.x > 1.0) col.x = 1.0;
            if (col.x < 0.0) col.x = 0.0;
            if (col.y > 1.0) col.y = 1.0;
            if (col.y < 0.0) col.y = 0.0;
            if (col.z > 1.0) col.z = 1.0;
            if (col.z < 0.0) col.z = 0.0;

            col.x = pow(col.x, 1.0 / 2.2);
            col.y = pow(col.y, 1.0 / 2.2);
            col.z = pow(col.z, 1.0 / 2.2);

            int buf_idx = (y * ctx->width + x) * 3;
            ctx->buffer[buf_idx + 0] = (unsigned char)(col.x * 255.0 + 0.5);
            ctx->buffer[buf_idx + 1] = (unsigned char)(col.y * 255.0 + 0.5);
            ctx->buffer[buf_idx + 2] = (unsigned char)(col.z * 255.0 + 0.5);
        }
    }
    return NULL;
}

int main() {
    int width = WIDTH;
    int height = HEIGHT;

    init_scene();

    unsigned char *img_buffer = (unsigned char *)malloc(width * height * 3);
    if (!img_buffer) return 1;

    Vec3 cam_pos, look_at, up;
    v_set(&cam_pos, 0.0, 1.15, 3.3);
    v_set(&look_at, 0.0, 0.0, -4.8);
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

    pthread_t threads[NUM_THREADS];
    ThreadContext contexts[NUM_THREADS];
    int rows_per_thread = height / NUM_THREADS;

    for (int t = 0; t < NUM_THREADS; t++) {
        contexts[t].start_y = t * rows_per_thread;
        contexts[t].end_y = (t == NUM_THREADS - 1) ? height : (t + 1) * rows_per_thread;
        contexts[t].width = width;
        contexts[t].height = height;
        contexts[t].cam_pos = cam_pos;
        contexts[t].forward = forward;
        contexts[t].right = right;
        contexts[t].cam_up = cam_up;
        contexts[t].aspect = aspect;
        contexts[t].fov_scale = fov_scale;
        contexts[t].buffer = img_buffer;

        pthread_create(&threads[t], NULL, render_thread_chunk, &contexts[t]);
    }

    for (int t = 0; t < NUM_THREADS; t++) {
        pthread_join(threads[t], NULL);
    }

    printf("P3\n%d %d\n255\n", width, height);
    for (int y = 0; y < height; y++) {
        for (int x = 0; x < width; x++) {
            int idx = (y * width + x) * 3;
            printf("%d %d %d\n", img_buffer[idx + 0], img_buffer[idx + 1], img_buffer[idx + 2]);
        }
    }

    free(img_buffer);
    return 0;
}
