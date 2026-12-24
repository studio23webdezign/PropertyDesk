<?php
/**
 * Archive template for Northern Reality properties.
 */
if (!defined('ABSPATH')) exit;
get_header();
?>
<main id="primary" class="site-main nrpl-archive">
  <header class="page-header nrpl-wrap">
    <h1 class="page-title"><?php esc_html_e('Properties', 'nr-property-listings'); ?></h1>
    <p><?php esc_html_e('Search available properties from Northern Reality Estate.', 'nr-property-listings'); ?></p>
  </header>
  <?php echo do_shortcode('[nr_property_search]'); ?>
</main>
<?php get_footer(); ?>
