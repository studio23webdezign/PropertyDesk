import { NextResponse } from "next/server";
import JSZip from "jszip";

export const runtime = "nodejs";

const plugin = String.raw`<?php
/**
 * Plugin Name: PropertyDesk DPG MyHome Gallery Repair
 * Description: Rebuilds MyHome listing galleries and featured images from imported DPG attachment records.
 * Version: 1.0.0
 * Author: PropertyDesk
 */
if (!defined('ABSPATH')) { exit; }
function propertydesk_dpg_repair_all_galleries() {
    $listing_ids = get_posts(array(
        'post_type' => 'myhome_listing',
        'post_status' => array('publish', 'draft', 'pending', 'private', 'future'),
        'posts_per_page' => -1,
        'fields' => 'ids',
        'meta_query' => array(array('key' => 'dpg_source_url', 'compare' => 'EXISTS')),
    ));
    $repaired = 0; $images_total = 0; $without_images = 0;
    foreach ($listing_ids as $listing_id) {
        $attachments = get_posts(array(
            'post_type' => 'attachment', 'post_status' => 'inherit',
            'post_parent' => $listing_id, 'posts_per_page' => -1, 'fields' => 'ids',
            'orderby' => array('menu_order' => 'ASC', 'ID' => 'ASC'),
        ));
        if (!$attachments) {
            $source_url = get_post_meta($listing_id, 'dpg_source_url', true);
            if ($source_url) {
                $attachments = get_posts(array(
                    'post_type' => 'attachment', 'post_status' => 'inherit',
                    'posts_per_page' => -1, 'fields' => 'ids',
                    'meta_key' => 'dpg_parent_listing_url', 'meta_value' => $source_url,
                    'orderby' => array('menu_order' => 'ASC', 'ID' => 'ASC'),
                ));
                foreach ($attachments as $position => $attachment_id) {
                    wp_update_post(array('ID' => $attachment_id, 'post_parent' => $listing_id, 'menu_order' => $position));
                }
            }
        }
        $attachments = array_values(array_unique(array_map('intval', $attachments)));
        if (!$attachments) { $without_images++; continue; }
        update_post_meta($listing_id, 'myhome_145', array_map('strval', $attachments));
        set_post_thumbnail($listing_id, $attachments[0]);
        $repaired++; $images_total += count($attachments);
    }
    return array('listings_found' => count($listing_ids), 'listings_repaired' => $repaired, 'images_linked' => $images_total, 'listings_without_images' => $without_images);
}
add_action('import_end', 'propertydesk_dpg_repair_all_galleries');
function propertydesk_dpg_gallery_repair_menu() {
    add_management_page('DPG Gallery Repair', 'DPG Gallery Repair', 'manage_options', 'propertydesk-dpg-gallery-repair', 'propertydesk_dpg_gallery_repair_page');
}
add_action('admin_menu', 'propertydesk_dpg_gallery_repair_menu');
function propertydesk_dpg_gallery_repair_page() {
    if (!current_user_can('manage_options')) { return; }
    echo '<div class="wrap"><h1>PropertyDesk DPG Gallery Repair</h1>';
    echo '<p>Run this after importing the DPG WordPress XML. It rebuilds each imported MyHome gallery using the real attachment IDs assigned by WordPress and sets the first photo as the featured image.</p>';
    if (isset($_GET['repaired'])) {
        echo '<div class="notice notice-success"><p>Repair complete: ' . esc_html((string) absint($_GET['repaired'])) . ' listings updated; ' . esc_html((string) absint($_GET['images'])) . ' images linked; ' . esc_html((string) absint($_GET['missing'])) . ' listings had no imported images.</p></div>';
    }
    echo '<form method="post" action="' . esc_url(admin_url('admin-post.php')) . '">';
    wp_nonce_field('propertydesk_dpg_gallery_repair');
    echo '<input type="hidden" name="action" value="propertydesk_dpg_gallery_repair">';
    submit_button('Repair imported DPG galleries');
    echo '</form></div>';
}
function propertydesk_dpg_gallery_repair_action() {
    if (!current_user_can('manage_options')) { wp_die('You are not allowed to run this repair.'); }
    check_admin_referer('propertydesk_dpg_gallery_repair');
    $result = propertydesk_dpg_repair_all_galleries();
    $url = add_query_arg(array('page' => 'propertydesk-dpg-gallery-repair', 'repaired' => $result['listings_repaired'], 'images' => $result['images_linked'], 'missing' => $result['listings_without_images']), admin_url('tools.php'));
    wp_safe_redirect($url); exit;
}
add_action('admin_post_propertydesk_dpg_gallery_repair', 'propertydesk_dpg_gallery_repair_action');
`;

export async function GET() {
  const zip = new JSZip();
  zip.file("propertydesk-dpg-gallery-repair/propertydesk-dpg-gallery-repair.php", plugin);
  zip.file("README.txt", "PropertyDesk DPG MyHome Gallery Repair\n\nInstall this plugin in WordPress before importing the DPG XML. After the import, open Tools > DPG Gallery Repair and click Repair imported DPG galleries. The plugin uses the actual attachment IDs created by WordPress, so the MyHome gallery and featured image are linked correctly.\n");
  const data = await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" });
  return new NextResponse(new Uint8Array(data), {
    headers: {
      "Content-Type": "application/zip",
      "Content-Disposition": 'attachment; filename="propertydesk-dpg-gallery-repair.zip"',
      "Content-Length": String(data.length),
      "Cache-Control": "no-store"
    }
  });
}
